// PIÙ CORE: divide un lavoro tra i core del computer.
//
// Va usato solo per calcoli in cui ogni elemento cambia soltanto sé stesso e non
// estrae numeri a caso: così la partita è la stessa, numero per numero, con uno o
// con dieci core.
#pragma once
#include <cstddef>
#include <functional>

int cores();                                       // quanti se ne usano (THREADS, o tutti)

// Chiama part(da, a) su pezzi di almeno grain elementi, in contemporanea, e aspetta la fine
void parallel(size_t n, size_t grain, const std::function<void(size_t, size_t)> &part);
