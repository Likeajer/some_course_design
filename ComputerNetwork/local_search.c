/* local_search.c: Local cache query helper for block/hit/miss decisions. */

#include "local_search.h"
#include <string.h>

local_search_result_t local_search(struct Cache* cache,
    const char* domain,
    char* ip_buf)
{
    if (!cache_lookup(cache, domain, 4, ip_buf)) {
        return STATUS_NOT_FOUND;
    }
    if (strcmp(ip_buf, "0.0.0.0") == 0) {
        return STATUS_BLOCK;
    }
    return STATUS_LOCAL_HIT;
}
