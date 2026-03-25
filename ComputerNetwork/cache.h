/* cache.h: Cache data structures and public cache APIs. */

#ifndef CACHE_H
#define CACHE_H

#include <time.h>
#include <stdbool.h>
#include <stdint.h>
#include<Windows.h>

#define CACHE_SIZE 4096

struct CacheEntry
{
    unsigned char domain[512];
    unsigned char ipAddr[16];
    unsigned char ipAddr6[40];
    time_t expireTime;
    bool is_static;

    struct CacheEntry* prev;
    struct CacheEntry* next;

    struct CacheEntry* hnext;
};

struct Cache
{
    struct CacheEntry* table[CACHE_SIZE];
    struct CacheEntry* head;
    struct CacheEntry* tail;
    CRITICAL_SECTION lock;
};

extern struct Cache global_cache;

void cache_init(struct Cache* cache);

void cache_destroy(struct Cache* cache);

void cache_insert(struct Cache* cache,
    const char* domain,
    const char* ip4,
    const char* ip6,
    uint32_t ttl);

bool cache_lookup(struct Cache* cache,
    const char* domain,
    int ip_version,
    char* ip_buf);

void cache_evict_if_needed(struct Cache* cache, int max_entries);
void cache_insert_static(struct Cache* cache,
    const char* domain,
    const char* ip4,
    const char* ip6,
    uint32_t ttl);
#endif
