--
-- SPDX-License-Identifier: BSD-2-Clause
--
-- PangeaHillsBSD's name and picture in FreeBSD's boot menu. The text versions are for screens without graphics.
-- Used when loader.conf.d/pangeahillsbsd.conf names it; FreeBSD's own pictures come back when that file is gone.

return {
	brand = {
		ascii = {
			image = {
	    "                                                  ",
	    "   P a n g e a H i l l s B S D                    ",
	    "   -----------------------------                  ",
	    "   FreeBSD, as a desktop                          ",
	    "                                                  ",
			},
		},
		fb = {
			image = "/boot/images/pangeahillsbsd-brand.png",
		},
	},
	logo = {
		ascii = {
			image = {
	    "                 o",
	    "        /\\",
	    "       /^^\\    /\\",
	    "      /    \\  /  \\",
	    "     /      \\/    \\",
	    "    /        \\     \\",
	    "-------------------------------",
			},
			shift = {x = 3, y = 2},
		},
		fb = {
			image = "/boot/images/pangeahillsbsd-logo.png",
			width = 15,
			shift = {x = 2, y = -2},
		},
	},
}
