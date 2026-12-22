"""Stage a portable controller in an empty folder from committed tangLoader inputs."""
from pathlib import Path
import argparse
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from loader_source import BASES, PROFILE, materialize

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory',type=Path)
parser.add_argument('--profile', choices=('rc97','cp101','v2'),default='v2')
args = parser.parse_args()
materialize(args.directory,args.profile)
print('Controller',BASES[args.profile],'portable profile',PROFILE)
