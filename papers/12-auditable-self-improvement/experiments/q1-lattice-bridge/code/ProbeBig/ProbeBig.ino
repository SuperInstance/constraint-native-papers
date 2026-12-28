// Heap-size probe: large BSS array, counter + magic stored inside it.
static unsigned char big[144 * 1024];
void setup() {
  big[0] = 0x11; big[1] = 0xEE; big[2] = 0xFF; big[3] = 0xC0;   /* magic C0FFEE11 LE */
  big[8] = 0xEF; big[9] = 0xBE; big[10] = 0xAD; big[11] = 0xDE; /* magic DEADBEEF LE */
}
void loop() {
  unsigned long c;
  memcpy(&c, big + 16, sizeof c);
  c++;
  memcpy(big + 16, &c, sizeof c);
  big[64 + (c % (sizeof big - 64))] = (unsigned char)c;
  delay(10);
}
