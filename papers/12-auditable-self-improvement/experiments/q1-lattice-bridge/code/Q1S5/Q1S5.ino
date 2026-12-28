// Q1 lattice bridge checksum — STM32U5 leg, S5 config (see RESULTS-Q1).
// Dims must be defined BEFORE including the core.
#define V 32
#define D 8
#define H 2
#define HD 4
#define TT 8
#define HID 32
#define SCQ 32768
#define NPARAM_ALLOC 1360
#define MCU_BUILD
#include "lattice_core.h"

void setup() {
  q1_setup_state();
  q1_run(1000);
}

void loop() {
}
