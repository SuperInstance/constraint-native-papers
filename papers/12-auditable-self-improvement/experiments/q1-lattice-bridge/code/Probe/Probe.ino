// Loader probe: magic + free-running counter in a findable struct.
struct probe { unsigned long magic0; unsigned long counter; unsigned long magic1; };
volatile struct probe g_probe = { 0xC0FFEE11UL, 0UL, 0xDEADBEEFUL };
void setup() { }
void loop() { g_probe.counter++; delay(10); }
