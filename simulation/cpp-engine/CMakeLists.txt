cmake_minimum_required(VERSION 3.20)
project(apex_simulation VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_BUILD_TYPE Release)
set(CMAKE_CXX_FLAGS_RELEASE "-O3 -march=native -DNDEBUG")

add_executable(physiology_sim 
    src/physiology_sim.cpp
)

target_include_directories(physiology_sim PRIVATE include)
target_compile_features(physiology_sim PRIVATE cxx_std_20)
target_compile_options(physiology_sim PRIVATE -Wall -Wextra -Wpedantic)

install(TARGETS physiology_sim DESTINATION bin)
