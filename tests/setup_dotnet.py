"""Which .NET SDK Setup uses to build the Companion, with made-up dotnet commands.

Run: python tests/setup_dotnet.py
Nothing is downloaded: the portable SDK is only named.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SYSTEM=Path(os.environ.get('SystemRoot','C:/Windows'))/'System32'
SCRIPT="""$ErrorActionPreference='Stop'
. '{tools}'
function Get-PortableTool([string]$name){{"portable $name"}}
Get-DotnetSdk
"""


@unittest.skipUnless(os.name=='nt','Setup runs on Windows')
class SetupDotnet(unittest.TestCase):
    def chosen(self,command):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder)
            if command:(folder/'dotnet.cmd').write_text('@echo off\n'+command+'\n')
            script=folder/'choose.ps1'
            script.write_text(SCRIPT.format(tools=ROOT/'tools/portable_tools.ps1'),encoding='utf-8-sig')
            env=dict(os.environ,PATH=f'{folder};{SYSTEM}',LOCALAPPDATA=str(folder))
            run=subprocess.run([SYSTEM/'WindowsPowerShell/v1.0/powershell.exe','-NoProfile','-ExecutionPolicy','Bypass',
                '-File',script],env=env,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=60)
            self.assertEqual(run.returncode,0,run.stderr)
            return run.stdout.strip().replace(str(folder/'dotnet.cmd'),'installed')

    def test_no_dotnet(self):
        self.assertEqual(self.chosen(None),'portable dotnet')

    def test_runtime_without_sdk(self):
        self.assertEqual(self.chosen('echo No .NET SDKs were found.>&2\nexit /b 145'),'portable dotnet')

    def test_older_sdk(self):
        self.assertEqual(self.chosen('echo 9.0.308'),'portable dotnet')

    def test_sdk_10(self):
        self.assertEqual(self.chosen('echo 10.0.101'),'installed')


if __name__=='__main__':unittest.main()
