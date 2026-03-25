/* log.h: Logging macros and global debug level declaration. */

#ifndef LOG_H
#define LOG_H

#include <stdio.h>

extern int debug_level;

#define LOG(level, fmt, ...) \
    do { \
        if (debug_level >= level) \
            printf(fmt "\n", ##__VA_ARGS__); \
    } while (0)

#endif
