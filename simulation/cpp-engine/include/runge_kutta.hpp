#pragma once
/** APEX Simulation — Runge-Kutta ODE Solver */
#include <functional>
#include <vector>

namespace apex {

using OdeFunc = std::function<std::vector<double>(double t, const std::vector<double>&)>;

struct RKResult {
    std::vector<double> times;
    std::vector<std::vector<double>> states;
};

RKResult rk4_integrate(
    const OdeFunc& f,
    const std::vector<double>& y0,
    double t0,
    double t_end,
    double dt
);

} // namespace apex
