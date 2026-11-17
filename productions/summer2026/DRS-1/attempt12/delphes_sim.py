from Gaudi.Configuration import *
from GaudiKernel import SystemOfUnits as units

import threading
import time


# Background, wall-clock-sampled RSS/VSize logging to investigate a suspected
# memory leak (delphes/delphes#217) at large event counts. A Gaudi algorithm
# can't be added here without compiling a component (confirmed: GaudiPython's
# PyAlgorithm isn't accepted by k4run's Configurable-based TopAlg), so this
# runs independently of the event loop. Sampling by time rather than by event
# keeps the log small regardless of event count.
def _log_memory(interval=60):
    while True:
        with open("/proc/self/status") as status:
            for line in status:
                if line.startswith(("VmRSS:", "VmSize:")):
                    print(f"[MemoryMonitor] {time.time():.0f} {line.strip()}", flush=True)
        time.sleep(interval)


threading.Thread(target=_log_memory, daemon=True).start()

from Configurables import EventDataSvc
from k4FWCore import ApplicationMgr, IOSvc
app = ApplicationMgr()
app.EvtMax = 100
app.EvtSel = "NONE"
app.ExtSvc += ["RndmGenSvc", EventDataSvc("EventDataSvc")]

from Configurables import HepMCFileReader
hepmc_reader = HepMCFileReader()
hepmc_reader.Filename = "events_gen.hepmc"

# Declared so --RndmGenSvc.Engine.Seeds is settable via CLI (RandomSeedFlag).
# Non-empty int default needed so k4run's CLI parser infers an int (not str)
# element type for Seeds; the value itself is always replaced by the
# command-line argument.
from Configurables import HepRndm__Engine_CLHEP__RanluxEngine_ as RndmEngine
rndmEngine = RndmEngine('RndmGenSvc.Engine')
rndmEngine.Seeds = [0]

# FCC-ee IDEA beamspot smearing, applied here rather than in the Gen stage,
# via the Gaudi VertexSmearingTool.
from Configurables import GaussSmearVertex
smeartool = GaussSmearVertex()
smeartool.xVertexSigma = 5.96e-3 * units.mm
smeartool.yVertexSigma = 23.8e-6 * units.mm
smeartool.zVertexSigma = 0.397 * units.mm
smeartool.tVertexSigma = 10.89 * units.mm

from Configurables import GenAlg
gun = GenAlg()
gun.SignalProvider = hepmc_reader
gun.VertexSmearingTool = smeartool
gun.hepmc.Path = "hepmc"
ApplicationMgr().TopAlg += [gun]

from Configurables import HepMCToEDMConverter
hepmc_converter = HepMCToEDMConverter()
hepmc_converter.hepmc.Path = "hepmc"
hepmc_converter.GenParticles.Path = "GenParticles"
ApplicationMgr().TopAlg += [hepmc_converter]

iosvc = IOSvc()
iosvc.Output = "output.root"
iosvc.outputCommands = ["keep *"]
iosvc.OutputType = "RNTuple"

from Configurables import k4SimDelphesAlg
delphesalg = k4SimDelphesAlg()
delphesalg.DelphesCard = "card_IDEA.tcl"
delphesalg.DelphesOutputSettings = "edm4hep_IDEA.tcl"
delphesalg.GenParticles.Path = "GenParticles"
delphesalg.OutputLevel = INFO
ApplicationMgr().TopAlg += [delphesalg]

from Configurables import EventCounter
ApplicationMgr().TopAlg += [EventCounter("EventCounter", Frequency=100, OutputLevel=INFO)]
