from GaudiKernel.Constants import INFO
from GaudiKernel import SystemOfUnits as units

import sys


def _pop_cli_float(flag, default):
    # k4run's own argparse only accepts flags tied to Gaudi Configurable
    # properties, so a plain --ecm flag has to be consumed here, before
    # k4run's later, strict parse_args() call sees (and rejects) it.
    if flag in sys.argv:
        i = sys.argv.index(flag)
        value = float(sys.argv[i + 1])
        del sys.argv[i: i + 2]
        return value
    return default


ecm = _pop_cli_float("--ecm", 240.0)  # GeV

from Configurables import EventDataSvc
from k4FWCore import ApplicationMgr, IOSvc
app = ApplicationMgr()
app.EvtMax = 100  # overridden in production by the per-job -n/--evt-max CLI value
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
# via the Gaudi VertexSmearingTool. Keyed by beam energy (ecm / 2); values
# are the "FSR parameters (2025)" column's Vertex sigma_x/y/z/t from
# https://github.com/HEP-FCC/FCCeePhysicsStudies/blob/master/General/README.md
# (citing arXiv:2505.00274, Table 2).
BEAMSPOT_SIGMA_FSR2025 = {
    45.6: dict(x=6.36 * units.micrometer, y=28.3 * units.nanometer, z=0.424 * units.mm, t=35.9 * units.ps),
    80.0: dict(x=15.56 * units.micrometer, y=31.8 * units.nanometer, z=0.999 * units.mm, t=12.5 * units.ps),
    120.0: dict(x=9.19 * units.micrometer, y=22.6 * units.nanometer, z=0.606 * units.mm, t=13.2 * units.ps),
    182.5: dict(x=26.17 * units.micrometer, y=31.1 * units.nanometer, z=1.198 * units.mm, t=5.50 * units.ps),
}
sigma = BEAMSPOT_SIGMA_FSR2025[ecm / 2]

from Configurables import GaussSmearVertex
smeartool = GaussSmearVertex()
smeartool.xVertexSigma = sigma["x"]
smeartool.yVertexSigma = sigma["y"]
smeartool.zVertexSigma = sigma["z"]
smeartool.tVertexSigma = sigma["t"]

from Configurables import GenAlg
gun = GenAlg()
gun.SignalProvider = hepmc_reader
gun.VertexSmearingTool = smeartool
gun.hepmc.Path = "hepmc"
app.TopAlg += [gun]

from Configurables import HepMCToEDMConverter
hepmc_converter = HepMCToEDMConverter()
hepmc_converter.hepmc.Path = "hepmc"
hepmc_converter.GenParticles.Path = "GenParticles"
app.TopAlg += [hepmc_converter]

from Configurables import k4SimDelphesAlg
delphesalg = k4SimDelphesAlg()
delphesalg.DelphesCard = "card_CLD.tcl"
delphesalg.DelphesOutputSettings = "edm4hep_CLD.tcl"
delphesalg.GenParticles.Path = "GenParticles"
delphesalg.OutputLevel = INFO
app.TopAlg += [delphesalg]

iosvc = IOSvc()
iosvc.Output = "output.root"
iosvc.outputCommands = ["keep *"]
iosvc.OutputType = "RNTuple"

from Configurables import EventCounter
app.TopAlg += [EventCounter("EventCounter", Frequency=100, OutputLevel=INFO)]
