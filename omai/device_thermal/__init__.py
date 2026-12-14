"""The device-thermal domain: the steady temperature of a device under its heat sources.

Two new nodes. VolumetricHeatSource (Sources tier) is the heat a region
generates per unit volume. DevicePeakTemperatureRise[transport_model=fourier]
(Device thermal tier) is the peak steady rise over the sink that Fourier
conduction gives. solve_steady_heat_conduction[transport_model=fourier] reads
the existing ThermalConductivity and InterfaceConductance nodes. The device
file (geometry, regions, interfaces) and the sink rides in conditions.
"""
