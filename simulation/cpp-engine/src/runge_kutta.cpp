#include "runge_kutta.hpp"
#include <stdexcept>

namespace apex {

RKResult rk4_integrate(
    const OdeFunc& f,
    const std::vector<double>& y0,
    double t0,
    double t_end,
    double dt
) {
    RKResult result;
    std::vector<double> y = y0;
    double t = t0;
    const size_t n = y0.size();

    while (t <= t_end + dt * 0.5) {
        result.times.push_back(t);
        result.states.push_back(y);

        auto k1 = f(t,        y);
        std::vector<double> y2(n), y3(n), y4(n);

        for (size_t i = 0; i < n; i++) y2[i] = y[i] + 0.5 * dt * k1[i];
        auto k2 = f(t + 0.5*dt, y2);
        for (size_t i = 0; i < n; i++) y3[i] = y[i] + 0.5 * dt * k2[i];
        auto k3 = f(t + 0.5*dt, y3);
        for (size_t i = 0; i < n; i++) y4[i] = y[i] + dt * k3[i];
        auto k4 = f(t + dt,    y4);

        for (size_t i = 0; i < n; i++)
            y[i] += (dt / 6.0) * (k1[i] + 2*k2[i] + 2*k3[i] + k4[i]);
        t += dt;
    }
    return result;
}

} // namespace apex
