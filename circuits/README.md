# Test circuits

Application circuits used to test WE component models, copied from the
examples that ship with LTspice (copyright Analog Devices, supplied for
informational/educational purposes) and renamed with the scheme
`tc<NN>_<brief_functionality>.asc`. Circuits referencing ADI ICs resolve
their symbols/models from the local LTspice installation at run time.

| File | Function | Original LTspice example |
| --- | --- | --- |
| tc01_lc_ladder_lowpass.asc | 5th-order passive LC ladder filter, AC 13–24 kHz | Educational/passive.asc |
| tc02_cohn_bandpass.asc | Cohn narrowband bandpass filter, AC 10–22 MHz | Educational/Cohn.asc |
| tc03_varactor_tuned_bandpass.asc | varactor-tuned filter, AC 1–50 MHz | Educational/varactor.asc |
| tc04_coupled_inductor_pair.asc | two coupled windings (transformer demo), transient | Educational/Transformer.asc |
| tc05_buck_converter_75uh.asc | LTC1076 buck converter, 75 µH / 400 µF, transient | jigs/1076.asc |
| tc06_buck_converter_300uh.asc | LTC1681 buck converter, 300 µH, transient | jigs/1681.asc |
| tc07_buck_converter_5uh.asc | LTC1767 buck converter, 5 µH, transient | jigs/1767-3.3.asc |
| tc08_buck_converter_33uh.asc | LTC3470 buck converter, 33 µH, transient | jigs/3470.asc |
| tc09_gate_driver_buck_1uh.asc | LTC4442 driver with 1 µH / 10 µF output, transient | jigs/4442-1.asc |
| tc10_ldo_regulator_200uf.asc | LTC3080 LDO, 200 µF output capacitor, transient | jigs/3080.asc |
| tc11_ldo_regulator_10uf.asc | LTC3080-1 LDO, 10 µF output capacitor, transient | jigs/3080-1.asc |
| tc12_adc_driver_100nf.asc | LTC6409 ADC driver, 100 nF capacitor, transient | jigs/6409.asc |
| tc13_active_lowpass_10nf.asc | LTC6600-15 active filter, 10 nF capacitor, transient | jigs/6600-15.asc |
| tc14_adc_reference_1uf.asc | AD4695 ADC, 1 µF reference capacitor, transient | jigs/AD4695.asc |
| tc15_boost_led_driver.asc | LT1932 step-up LED driver, transient | jigs/1932.asc |
| tc16_boost_led_driver.asc | LT1937 step-up LED driver, transient | jigs/1937.asc |
| tc17_charge_pump_led_driver.asc | LTC3201 charge-pump driver, 6 LED strings, transient | jigs/3201.asc |
