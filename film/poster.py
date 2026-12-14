"""Make the cover from the exact three-trial camera plate."""
from edit import FILM, Image, GOLD, WHITE, shot, text, shade

cover = Image.fromarray(shade(shot('machine',20.85),230,1060,.82))
text(cover,'T H E   R E L A Y',100,143,37,'Medium',GOLD,track=3)
text(cover,'ChorePilot',90,270,149,'Semibold',WHITE,track=-7)
cover.save(FILM/'cover.jpg',quality=94,subsampling=0)
