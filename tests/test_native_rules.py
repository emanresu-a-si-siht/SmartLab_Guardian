"""Cross-check the PlatformIO AUTO rules against the original controller model."""
import itertools
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from gateway.sim.logic import Controller

ROOT = Path(__file__).resolve().parents[1]

class NativeRules(unittest.TestCase):
    @unittest.skipUnless(shutil.which("g++"), "g++ needed for native AUTO comparison")
    def test_outputs_match_reference(self):
        cases = list(itertools.product((-32768, 2799, 2800, 2900, 3000, 3001),
                                       (29, 30, 35, 40, 41), (False, True),
                                       (False, True), (False, True)))
        code = """
#include "control_rules.h"
#include <iostream>
int main(){
    int t,b; bool recent,fan,light,vent;
    while(std::cin>>t>>b>>recent>>fan>>light){
        automaticOutputs(t,b,recent,fan,light,vent);
        std::cout<<fan<<light<<vent<<'\\n';
    }
}
"""
        expected = []
        for t, b, recent, fan, light in cases:
            c = Controller()
            c.last, c.last_motion = 1, 1 if recent else None
            c.temp, c.light_pct = None if t == -32768 else t / 100, b
            c.fan, c.light = fan, light
            c.tick(1)
            expected.append("".join(str(int(x)) for x in (c.fan, c.light, c.vent)))
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp)/"rules"
            subprocess.run(["g++","-std=c++11","-I",str(ROOT/"firmware/src"),"-x","c++","-","-o",str(exe)],input=code,text=True,check=True)
            stream = "".join(" ".join(str(int(x)) for x in row)+"\n" for row in cases)
            run = subprocess.run([str(exe)],input=stream,capture_output=True,text=True,check=True)
        self.assertEqual(run.stdout.splitlines(),expected)

    @unittest.skipUnless(shutil.which("g++"), "g++ needed for native indicator test")
    def test_security_indicator_colors(self):
        code = """
#include "control_rules.h"
#include <cassert>

void check(bool security, bool light, bool alarm, bool ack, bool maintenance,
           uint64_t ms, uint32_t room, uint32_t onboard) {
    auto c = indicatorColors(security, light, alarm, ack, maintenance, ms);
    assert(c.room == room);
    assert(c.onboard == onboard);
}

int main() {
    // SECURITY idle and both blink phases, including phase boundaries.
    check(true, false, false, false, false, 0, 0, 0);
    check(true, false, true, false, false, 0, 0x300000, 0x600000);
    check(true, false, true, false, false, 499, 0x300000, 0x600000);
    check(true, false, true, false, false, 500, 0, 0);
    check(true, false, true, false, false, 999, 0, 0);
    check(true, false, true, false, false, 1000, 0x300000, 0x600000);
    // Acknowledged alarm is steady orange, cleared alarm is dark.
    check(true, false, true, true, false, 0, 0x301000, 0x602000);
    check(true, false, true, true, false, 750, 0x301000, 0x602000);
    check(true, false, false, false, false, 750, 0, 0);
    // AUTO/MANUAL keep the white room light, even if an alarm is still latched.
    check(false, true, false, false, false, 0, 0x202020, 0);
    check(false, false, false, false, false, 0, 0, 0);
    check(false, true, true, false, false, 0, 0x202020, 0x600000);
    check(false, true, true, false, false, 500, 0x202020, 0);
    // Link fault is blue on the onboard LED only, and never replaces a latched alarm.
    auto fault = indicatorColors(true,false,false,false,false,0,false);
    assert(fault.onboard == 0x000060 && fault.room == 0);
    assert(indicatorColors(true,false,false,false,false,500,false).onboard == 0);
    assert(indicatorColors(true,false,true,false,false,0,false).onboard == 0x600000);
    assert(indicatorColors(true,false,true,true,false,500,false).onboard == 0x602000);
    assert(indicatorColors(false,true,false,false,false,0,false).room == 0x202020);
    assert(indicatorColors(true,false,false,false,true,0,false).onboard == 0);
    // Exercise output policy across all mode, freshness and maintenance combinations.
    for (int mode=0; mode<3; ++mode)
        for (int fresh=0; fresh<2; ++fresh)
            for (int maintenance=0; maintenance<2; ++maintenance) {
                bool fan=true, light=true, vent=true;
                applyOutputPolicy(mode==1,mode==0,fresh,maintenance,3100,10,true,fan,light,vent);
                bool expected=!maintenance && (mode==1 || (mode==0 && fresh));
                assert(fan==expected && light==expected && vent==expected);
                fan=false; light=false; vent=false;
                applyOutputPolicy(mode==1,mode==0,fresh,maintenance,3100,10,true,fan,light,vent);
                expected=!maintenance && mode==0 && fresh;
                assert(fan==expected && light==expected && vent==expected);
            }
    // Maintenance suppresses both indicators.
    check(true, false, true, false, true, 0, 0, 0);
    check(false, true, true, true, true, 0, 0, 0);
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "indicators"
            subprocess.run(["g++", "-std=c++11", "-I", str(ROOT / "firmware/src"),
                            "-x", "c++", "-", "-o", str(exe)],
                           input=code, text=True, check=True)
            subprocess.run([str(exe)], check=True)
