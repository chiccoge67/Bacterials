#include "parallel.h"

#include <algorithm>
#include <atomic>
#include <condition_variable>
#include <mutex>
#include <thread>
#include <vector>

#include "config.h"

namespace {

class Crew {                                       // i lavoratori restano pronti tra un lavoro e l'altro
public:
    ~Crew() { hire(0); }

    void run(int hands, size_t n, size_t size, const std::function<void(size_t, size_t)> &part) {
        if (static_cast<int>(workers.size()) != hands - 1) hire(hands - 1);
        {
            std::lock_guard<std::mutex> lock(m);
            job = &part;
            total = n;
            piece = size;
            next = 0;
            busy = static_cast<int>(workers.size());
            round++;
        }
        wake.notify_all();
        work();                                    // anche chi chiama lavora
        std::unique_lock<std::mutex> lock(m);
        done.wait(lock, [&] { return busy == 0; });
    }

private:
    std::vector<std::thread> workers;
    std::mutex m;
    std::condition_variable wake, done;
    const std::function<void(size_t, size_t)> *job = nullptr;
    size_t total = 0, piece = 1;
    std::atomic<size_t> next{0};
    int busy = 0;
    unsigned round = 0;
    bool quit = false;

    void work() {
        for (size_t from; (from = next.fetch_add(piece)) < total;) (*job)(from, std::min(from + piece, total));
    }
    void hire(int n) {
        {
            std::lock_guard<std::mutex> lock(m);
            quit = true;
        }
        wake.notify_all();
        for (std::thread &t : workers) t.join();
        workers.clear();
        quit = false;
        for (int k = 0; k < n; k++)
            workers.emplace_back([this, seen = round]() mutable {
                for (;;) {
                    {
                        std::unique_lock<std::mutex> lock(m);
                        wake.wait(lock, [&] { return quit || round != seen; });
                        if (quit) return;
                        seen = round;
                    }
                    work();
                    std::lock_guard<std::mutex> lock(m);
                    if (--busy == 0) done.notify_one();
                }
            });
    }
};

}  // namespace

int cores() {
    static const int all = std::max(1, static_cast<int>(std::thread::hardware_concurrency()));
    return C::THREADS >= 1 ? std::min(static_cast<int>(C::THREADS), 64) : std::min(all, 16);
}

void parallel(size_t n, size_t grain, const std::function<void(size_t, size_t)> &part) {
    const int hands = static_cast<int>(std::min<size_t>(static_cast<size_t>(cores()), n / std::max<size_t>(grain, 1)));
    if (hands < 2) {
        if (n) part(0, n);
        return;
    }
    static Crew crew;
    // pezzi più piccoli della parte di ognuno: chi finisce prima ne prende un altro
    crew.run(cores(), n, std::max(grain, n / (static_cast<size_t>(cores()) * 4) + 1), part);
}
