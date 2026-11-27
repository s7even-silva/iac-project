#include "SpectrumSampler.hh"
#include "Randomize.hh"

#include <fstream>
#include <sstream>
#include <iostream>
#include <algorithm>
#include <cmath>

SpectrumSampler::SpectrumSampler(const G4String& csvFilename)
{
  std::ifstream file(csvFilename);
  if (!file.is_open()) {
    G4cerr << "SpectrumSampler: no se pudo abrir " << csvFilename << G4endl;
    return;
  }

  std::vector<G4double> energies;
  std::vector<G4double> fluxes;

  std::string line;
  while (std::getline(file, line)) {
    if (line.empty() || line[0] == '#') continue;
    std::replace(line.begin(), line.end(), ',', ' ');
    std::istringstream iss(line);
    G4double e, f;
    if (iss >> e >> f) {
      energies.push_back(e);
      fluxes.push_back(f);
    }
  }
  file.close();

  if (energies.size() < 2) {
    G4cerr << "SpectrumSampler: " << csvFilename
           << " tiene muy pocos puntos validos." << G4endl;
    return;
  }

  fEnergy = energies;
  fFlux = fluxes;
  fCDF.resize(energies.size(), 0.0);
  for (size_t i = 1; i < energies.size(); ++i) {
    G4double dE = energies[i] - energies[i-1];
    G4double avgFlux = 0.5 * (fluxes[i] + fluxes[i-1]);
    fCDF[i] = fCDF[i-1] + avgFlux * dE;
  }
  fIntegratedFlux = fCDF.back();
  for (auto& c : fCDF) c /= fIntegratedFlux;
}

G4double SpectrumSampler::SampleEnergy() const
{
  if (fCDF.empty()) return 0.0;

  G4double u = G4UniformRand();
  auto it = std::lower_bound(fCDF.begin(), fCDF.end(), u);
  size_t idx = std::distance(fCDF.begin(), it);
  if (idx == 0) return fEnergy.front();
  if (idx >= fEnergy.size()) return fEnergy.back();

  G4double c0 = fCDF[idx-1], c1 = fCDF[idx];
  G4double e0 = fEnergy[idx-1], e1 = fEnergy[idx];
  G4double frac = (c1 > c0) ? (u - c0) / (c1 - c0) : 0.0;
  return e0 + frac * (e1 - e0);
}

G4double SpectrumSampler::FluxAt(G4double e) const
{
  const auto it = std::upper_bound(fEnergy.begin(), fEnergy.end(), e);
  if (it == fEnergy.begin()) return fFlux.front();
  if (it == fEnergy.end()) return fFlux.back();
  const std::size_t i = std::distance(fEnergy.begin(), it);
  const G4double f = (e - fEnergy[i-1]) / (fEnergy[i] - fEnergy[i-1]);
  return (1. - f) * fFlux[i-1] + f * fFlux[i];
}

G4double SpectrumSampler::SampleEnergyBetween(G4double low, G4double high) const
{
  if (fEnergy.empty() || !(low < high) || low < fEnergy.front() || high > fEnergy.back()) return -1.;
  // Nodos: los extremos del rango y los puntos del archivo entre ellos.
  std::vector<G4double> e{low}, f{FluxAt(low)};
  for (std::size_t i = 0; i < fEnergy.size(); ++i)
    if (fEnergy[i] > low && fEnergy[i] < high) {
      e.push_back(fEnergy[i]);
      f.push_back(fFlux[i]);
    }
  e.push_back(high);
  f.push_back(FluxAt(high));
  std::vector<G4double> area(e.size(), 0.);  // area acumulada (trapecios)
  for (std::size_t i = 1; i < e.size(); ++i) area[i] = area[i-1] + 0.5 * (f[i-1] + f[i]) * (e[i] - e[i-1]);
  if (!(area.back() > 0.)) return -1.;
  const G4double target = G4UniformRand() * area.back();
  std::size_t i = std::upper_bound(area.begin(), area.end(), target) - area.begin();
  i = std::min(std::max<std::size_t>(i, 1), e.size() - 1);
  // Dentro del intervalo la densidad es lineal: se invierte su CDF cuadratica,
  // f0 t + s t^2 / 2 = a, en la forma estable t = 2a / (f0 + sqrt(f0^2 + 2 s a)).
  const G4double a = target - area[i-1], width = e[i] - e[i-1];
  const G4double slope = (f[i] - f[i-1]) / width;
  const G4double root = std::sqrt(std::max(f[i-1] * f[i-1] + 2. * slope * a, 0.));
  const G4double t = f[i-1] + root > 0. ? 2. * a / (f[i-1] + root) : 0.;
  return std::min(e[i-1] + t, e[i]);
}
