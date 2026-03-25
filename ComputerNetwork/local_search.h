/* local_search.h: Result status enum and local search declaration. */

#ifndef LOCAL_SEARCH_H
#define LOCAL_SEARCH_H

#include "cache.h"
#include <stdbool.h>

typedef enum {
    STATUS_BLOCK = 0,
    STATUS_LOCAL_HIT = 1,
    STATUS_NOT_FOUND = 2
} local_search_result_t;

local_search_result_t local_search(struct Cache* cache,
    const char* domain,
    char* ip_buf);

#endif
