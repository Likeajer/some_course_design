/* read_local.h: Declaration for static DNS rules loading API. */

#ifndef READ_LOCAL_H
#define READ_LOCAL_H

#include "cache.h"

int load_local_table(const char* filename, struct Cache* cache, uint32_t ttl);

#endif
