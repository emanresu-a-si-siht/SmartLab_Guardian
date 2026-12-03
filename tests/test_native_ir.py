"""Native checks of IR key lookup and action slot layout."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class NativeIR(unittest.TestCase):
    @unittest.skipUnless(shutil.which("g++"), "g++ required")
    def test_lookup(self):
        code = r'''
#include "ir_keys.h"
#include <cassert>
#include <cstring>
int main() {
    IrKey keys[irKeyCount]{};
    IrKey k{1,0,0x45,1};
    assert(findIrKey(keys,k)==-1);
    keys[0]=k;
    assert(findIrKey(keys,k)==0);
    assert(findIrKey(keys,IrKey{2,0,0x45,1})==-1);
    assert(findIrKey(keys,IrKey{1,1,0x45,1})==-1);
    assert(findIrKey(keys,IrKey{1,0,0x46,1})==-1);
    assert(findIrKey(keys,IrKey{1,0,0x45,0})==-1);
    keys[6]=IrKey{1,0,0x47,1};
    assert(findIrKey(keys,keys[6])==6);
    assert(strcmp(irActionName(0),"AUTO")==0);
    assert(strcmp(irActionName(6),"ACK")==0);
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "ir"
            subprocess.run(["g++","-std=c++11","-Wall","-Wextra",
                            "-I",str(ROOT/"firmware/src"),"-x","c++","-",
                            "-o",str(exe)],input=code,text=True,check=True)
            subprocess.run([str(exe)],check=True)
