# BACTERIALS in C++. Per compilare: ./compila.sh (oppure i comandi cmake qui sotto)
#   cmake -S . -B build && cmake --build build -j
# Il programma finisce accanto a questo file, vicino a parametri.txt.
cmake_minimum_required(VERSION 3.16)
project(bacterials CXX)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_package(ZLIB REQUIRED)
find_package(Threads REQUIRED)
find_package(PkgConfig REQUIRED)
pkg_check_modules(SDL REQUIRED IMPORTED_TARGET sdl2 SDL2_ttf)

file(GLOB SOURCES CONFIGURE_DEPENDS src/*.cpp)
list(REMOVE_ITEM SOURCES ${CMAKE_SOURCE_DIR}/src/main.cpp)

# tutto tranne la finestra: serve anche alle prove
add_library(motore STATIC ${SOURCES})
target_include_directories(motore PUBLIC src)
target_link_libraries(motore PUBLIC PkgConfig::SDL ZLIB::ZLIB Threads::Threads)
target_compile_options(motore PUBLIC -Wall -Wextra)

add_executable(bacterials src/main.cpp)
target_link_libraries(bacterials PRIVATE motore)
set_target_properties(bacterials PROPERTIES RUNTIME_OUTPUT_DIRECTORY ${CMAKE_SOURCE_DIR})

# PROVE: cmake -DPROVE=ON ... (vedi README.md)
option(PROVE "compila anche i programmi di prova" OFF)
if(PROVE)
  foreach(p traccia salvataggio foto cibo onnivori corpi missioni tempo acqua simbiosi multicellulare)
    add_executable(prova_${p} prove/${p}.cpp)
    target_link_libraries(prova_${p} PRIVATE motore)
  endforeach()
endif()
