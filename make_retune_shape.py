# TOO MANY FOLDS (reported twice: "each bolt folds too many times").  24 straight
# runs over a ~0.5 m bolt is one corner every 2 cm; on a 3 cm barrel the azimuth
# step is an ANGLE, so 24 corners read as a fine sawtooth rather than a bolt.  It
# is handled by the "trunk runs" sub near the top of this file, now 7 - one corner
# every ~7 cm - which also stops a bolt that grazes the silhouette from stacking
# into a vertical braid.

