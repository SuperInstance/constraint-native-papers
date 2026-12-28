// malloc-arena probe: tiny BSS; state lives in a malloc'd block.
#include <stdlib.h>
#include <string.h>
static unsigned char *blk;
void setup() {
  blk = (unsigned char *)malloc(600UL * 1024UL);
  if (blk) {
    blk[0] = 0x11; blk[1] = 0xEE; blk[2] = 0xFF; blk[3] = 0xC0;
    blk[8] = 0xEF; blk[9] = 0xBE; blk[10] = 0xAD; blk[11] = 0xDE;
    memset(blk + 64, 0xA5, 600UL * 1024UL - 64);
  }
}
void loop() {
  if (blk) {
    unsigned long c;
    memcpy(&c, blk + 16, sizeof c);
    c++;
    memcpy(blk + 16, &c, sizeof c);
  }
  delay(10);
}
