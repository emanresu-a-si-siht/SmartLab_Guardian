"""Native checks of 16x2 LCD formatting; no hardware required."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

class NativeLcd(unittest.TestCase):
    @unittest.skipUnless(shutil.which("g++"), "g++ required")
    def test_lcd_rows(self):
        code = r'''
#include "lcd_rows.h"
#include <cassert>
#include <cstring>

void check(const LcdRows &r, const char *a, const char *b) {
    assert(strlen(r.top) == 16 && strlen(r.bottom) == 16);
    assert(strncmp(r.top, a, strlen(a)) == 0);
    assert(strncmp(r.bottom, b, strlen(b)) == 0);
    for (size_t i = strlen(a); i < 16; ++i) assert(r.top[i] == ' ');
    for (size_t i = strlen(b); i < 16; ++i) assert(r.bottom[i] == ' ');
}
int main() {
    check(formatLcd("AUTO",true,false,false,false,3100,6900,53,true,true,true,0),
          "AUTO T:31.0C","H:69% L:53%");
    check(formatLcd("AUTO",true,false,false,false,3100,6900,53,true,true,true,3000),
          "AUTO OUTPUTS","LED:1 F:1 V:1");
    check(formatLcd("AUTO",true,false,false,false,-32768,-32768,0,false,false,false,0),
          "AUTO T:--","H:-- L:0%");
    check(formatLcd("AUTO",true,false,false,false,-4000,10000,100,false,false,false,0),
          "AUTO T:-40.0C","H:100% L:100%");
    check(formatLcd("MANUAL",true,false,false,false,3100,6900,53,true,false,true,0),
          "MANUAL","LED:1 F:0 V:1");
    check(formatLcd("SECURITY",true,false,false,false,3100,6900,53,false,false,false,0),
          "SECURITY","ROOM SECURE");
    check(formatLcd("SECURITY",true,false,true,false,3100,6900,53,false,false,false,0),
          "SECURITY ALARM","INTRUDER ALERT!");
    check(formatLcd("SECURITY",true,false,true,true,3100,6900,53,false,false,false,0),
          "SECURITY ALARM","ACK - WAIT PIR");
    check(formatLcd("SECURITY",false,false,true,true,3100,6900,53,false,false,false,0),
          "SECURITY ALARM","SENSOR OFFLINE");
    check(formatLcd("AUTO",false,false,false,false,3100,6900,53,false,false,false,0),
          "AUTO","SENSOR OFFLINE");
    check(formatLcd("MANUAL",false,false,false,false,3100,6900,53,true,false,true,0),
          "MANUAL OFFLINE","LED:1 F:0 V:1");
    check(formatLcd("SECURITY",false,false,false,false,3100,6900,53,false,false,false,0),
          "SECURITY","SENSOR OFFLINE");
    check(formatLcd("SECURITY",true,true,true,false,3100,6900,53,false,false,false,0),
          "SECURITY","OTA / MAINT");
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "lcd"
            subprocess.run(["g++", "-std=c++11", "-Wall", "-Wextra",
                            "-I", str(ROOT / "firmware/src"), "-x", "c++", "-",
                            "-o", str(exe)], input=code, text=True, check=True)
            subprocess.run([str(exe)], check=True)
