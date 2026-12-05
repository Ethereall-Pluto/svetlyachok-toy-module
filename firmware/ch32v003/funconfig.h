#ifndef _FUNCONFIG_H
#define _FUNCONFIG_H

// 24 МГц від HSI без PLL: мелодії і ШІМ вистачає, струм в активному режимі менший (~5,7 проти ~7,4 мА при 5 В за даташитом).
#define FUNCONF_USE_PLL 0
#define FUNCONF_SYSTEM_CORE_CLOCK 24000000
#define FUNCONF_USE_DEBUGPRINTF 0

#endif
