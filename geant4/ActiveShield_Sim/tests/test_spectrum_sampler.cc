// R8: SpectrumSampler::SampleEnergyBetween muestrea con densidad igual al
// flujo lineal entre los puntos del archivo, solo dentro del rango pedido, y
// rechaza los rangos fuera del archivo (ctest spectrum_sampler).
#include "SpectrumSampler.hh"

#include <cmath>
#include <cstdio>
#include <fstream>
#include <vector>

namespace {

// Flujo lineal entre los puntos (1, 0), (2, 4), (4, 2), (8, 6).
const std::vector<double> kEnergy{1., 2., 4., 8.}, kFlux{0., 4., 2., 6.};

double Flux(double e)
{
  for (std::size_t i = 1; i < kEnergy.size(); ++i)
    if (e <= kEnergy[i]) {
      const double f = (e - kEnergy[i-1]) / (kEnergy[i] - kEnergy[i-1]);
      return (1. - f) * kFlux[i-1] + f * kFlux[i];
    }
  return kFlux.back();
}

// Integral exacta del flujo lineal a trozos entre a y b (trapecios entre nodos).
double Area(double a, double b)
{
  std::vector<double> nodes{a};
  for (double e : kEnergy)
    if (e > a && e < b) nodes.push_back(e);
  nodes.push_back(b);
  double total = 0.;
  for (std::size_t i = 1; i < nodes.size(); ++i)
    total += 0.5 * (Flux(nodes[i-1]) + Flux(nodes[i])) * (nodes[i] - nodes[i-1]);
  return total;
}

int Fail(const char* message)
{
  std::printf("FAIL: %s\n", message);
  return 1;
}

}  // namespace

int main()
{
  const char* path = "test_spectrum_sampler.csv";
  {
    std::ofstream f(path);
    f << "# energia,flujo\n";
    for (std::size_t i = 0; i < kEnergy.size(); ++i) f << kEnergy[i] << "," << kFlux[i] << "\n";
  }
  SpectrumSampler sampler(path);
  const double low = 1.5, high = 6.;
  const int n = 200000;
  const std::vector<double> checks{1.75, 2., 3., 4., 5., 5.9};
  std::vector<int> below(checks.size(), 0);
  for (int k = 0; k < n; ++k) {
    const double e = sampler.SampleEnergyBetween(low, high);
    if (!(e >= low && e <= high)) return Fail("energia fuera del rango pedido");
    for (std::size_t j = 0; j < checks.size(); ++j) below[j] += e <= checks[j];
  }
  // CDF empirica frente a la exacta: 4 desviaciones estandar de una binomial como mucho.
  for (std::size_t j = 0; j < checks.size(); ++j) {
    const double expected = Area(low, checks[j]) / Area(low, high);
    const double got = double(below[j]) / n;
    if (std::abs(got - expected) > 4. * std::sqrt(expected * (1. - expected) / n) + 1e-12) {
      std::printf("CDF(%g): %g frente a %g\n", checks[j], got, expected);
      return Fail("la energia no sigue el flujo lineal a trozos");
    }
  }
  if (sampler.SampleEnergyBetween(0.5, 3.) != -1. || sampler.SampleEnergyBetween(3., 9.) != -1. ||
      sampler.SampleEnergyBetween(3., 3.) != -1.)
    return Fail("acepto un rango fuera del archivo o vacio");
  std::printf("OK spectrum_sampler\n");
  return 0;
}
