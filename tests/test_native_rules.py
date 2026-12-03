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
