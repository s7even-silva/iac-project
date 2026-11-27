#pragma once
#include "globals.hh"
#include <vector>

// Lee un CSV de dos columnas: energia, flujo/fluencia diferencial, y
// muestrea energias siguiendo esa distribucion (metodo de la CDF, por
// integracion trapezoidal). Que tan real es esa distribucion depende de
// que fuente este activa en data/ (ver scripts/select_spectrum_source.py);
// algunas combinaciones siguen siendo placeholders, ver docs/checklist_espectros_reales.md.
class SpectrumSampler {
public:
  explicit SpectrumSampler(const G4String& csvFilename);

  G4double SampleEnergy() const;
  G4bool IsValid() const { return !fEnergy.empty(); }

  // R8 (estratos, referencia de P4): energia con densidad igual al flujo
  // lineal entre los puntos del archivo, restringido a [low, high], como los
  // pesos de scripts/energy_bins.py. Devuelve -1 si el rango no esta dentro
  // del archivo o no tiene flujo. (SampleEnergy() usa densidad constante
  // dentro de cada intervalo; se conserva para no cambiar los modos viejos.)
  G4double SampleEnergyBetween(G4double low, G4double high) const;

  // Integral trapezoidal del flujo/fluencia diferencial tal cual esta en el
  // CSV (antes de normalizar a CDF), en las unidades nativas del archivo:
  // particles/(day*cm2) para los CSV de GCR (flujo), particles/cm2 para los
  // de SEP (fluencia de evento). Es el "flujo/fluencia integrado" que usa
  // RunAction para la normalizacion a dosis absoluta -- ver AGENTS.md.
  G4double GetIntegratedFlux() const { return fIntegratedFlux; }

private:
  G4double FluxAt(G4double e) const;  // lineal entre los puntos del archivo
  std::vector<G4double> fEnergy;
  std::vector<G4double> fFlux;
  std::vector<G4double> fCDF;
  G4double fIntegratedFlux = 0.0;
};
