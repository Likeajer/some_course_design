/* cache.c: Thread-safe DNS cache implementation with LRU behavior. */

#define _CRT_SECURE_NO_WARNINGS
#include "cache.h"
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include<stdio.h>

static uint32_t hash_djb2(const unsigned char* str) {
    uint32_t hash = 5381;
    unsigned char c;
    while ((c = *str++) != 0) {
        hash = ((hash << 5) + hash) + c;
    }
    return (hash & 0x7FFFFFFF) % CACHE_SIZE;
}

static void unlink_lru(struct Cache* cache, struct CacheEntry* node) {
    if (!node) return;
    if (node->prev) {
        node->prev->next = node->next;
    }
    else {

        cache->head = node->next;
    }
    if (node->next) {
        node->next->prev = node->prev;
    }
    else {

        cache->tail = node->prev;
    }
    node->prev = node->next = NULL;
}

static void link_to_head(struct Cache* cache, struct CacheEntry* node) {
    node->prev = NULL;
    node->next = cache->head;
    if (cache->head) {
        cache->head->prev = node;
    }
    cache->head = node;
    if (!cache->tail) {
        cache->tail = node;
    }
}

static void unlink_bucket_chain(struct Cache* cache, int idx, struct CacheEntry* node) {
    struct CacheEntry* cur = cache->table[idx];
    struct CacheEntry* prev = NULL;
    while (cur) {
        if (cur == node) {
            if (prev) {
                prev->hnext = cur->hnext;
            }
            else {

                cache->table[idx] = cur->hnext;
            }
            cur->hnext = NULL;
            return;
        }
        prev = cur;
        cur = cur->hnext;
    }
}

void cache_init(struct Cache* cache) {
    InitializeCriticalSection(&cache->lock);
    for (int i = 0; i < CACHE_SIZE; i++) {
        cache->table[i] = NULL;
    }
    cache->head = cache->tail = NULL;
}

void cache_destroy(struct Cache* cache) {
    EnterCriticalSection(&cache->lock);
    for (int i = 0; i < CACHE_SIZE; i++) {
        struct CacheEntry* cur = cache->table[i];
        while (cur) {
            struct CacheEntry* n = cur->hnext;
            free(cur);
            cur = n;
        }
        cache->table[i] = NULL;
    }
    cache->head = cache->tail = NULL;
    LeaveCriticalSection(&cache->lock);
    DeleteCriticalSection(&cache->lock);
}

static void evict_oldest(struct Cache* cache) {
    if (!cache->tail) return;

    struct CacheEntry* old = cache->tail;
    struct CacheEntry* candidate = NULL;

    while (old) {
        if (!old->is_static) {
            candidate = old;
            break;
        }
        old = old->prev;
    }

    if (!candidate) {

        return;
    }

    uint32_t idx = hash_djb2(candidate->domain);
    unlink_lru(cache, candidate);
    unlink_bucket_chain(cache, idx, candidate);
    free(candidate);
}

void cache_evict_if_needed(struct Cache* cache, int max_entries) {
    int count = 0;
    struct CacheEntry* p = cache->head;
    while (p) {
        count++;
        p = p->next;
    }
    while (count > max_entries) {
        evict_oldest(cache);
        count--;
    }
}

void cache_insert(struct Cache* cache,
    const char* domain,
    const char* ip4,
    const char* ip6,
    uint32_t ttl)
{
    EnterCriticalSection(&cache->lock);

    cache_evict_if_needed(cache, CACHE_SIZE * 0.9);
    time_t now = time(NULL);
    time_t exp = now + (time_t)ttl;
    uint32_t idx = hash_djb2((const unsigned char*)domain);

    struct CacheEntry* cur = cache->table[idx];
    while (cur) {
        if (strcmp((const char*)cur->domain, domain) == 0) {

            if (ip4 && ip4[0] != '\0') {
                strncpy((char*)cur->ipAddr, ip4, sizeof(cur->ipAddr) - 1);
                cur->ipAddr[sizeof(cur->ipAddr) - 1] = '\0';
            }
            if (ip6 && ip6[0] != '\0') {
                strncpy((char*)cur->ipAddr6, ip6, sizeof(cur->ipAddr6) - 1);
                cur->ipAddr6[sizeof(cur->ipAddr6) - 1] = '\0';
            }
            cur->expireTime = exp;
            unlink_lru(cache, cur);
            link_to_head(cache, cur);
            LeaveCriticalSection(&cache->lock);
            return;
        }
        cur = cur->hnext;
    }

    struct CacheEntry* node = (struct CacheEntry*)malloc(sizeof(struct CacheEntry));
    if (!node) {
        LeaveCriticalSection(&cache->lock);
        return;
    }
    memset(node, 0, sizeof(*node));
    strncpy((char*)node->domain, domain, sizeof(node->domain) - 1);
    node->domain[sizeof(node->domain) - 1] = '\0';
    if (ip4) {
        strncpy((char*)node->ipAddr, ip4, sizeof(node->ipAddr) - 1);
        node->ipAddr[sizeof(node->ipAddr) - 1] = '\0';
    }
    if (ip6) {
        strncpy((char*)node->ipAddr6, ip6, sizeof(node->ipAddr6) - 1);
        node->ipAddr6[sizeof(node->ipAddr6) - 1] = '\0';
    }
    node->expireTime = exp;
    node->prev = node->next = node->hnext = NULL;

    node->hnext = cache->table[idx];
    cache->table[idx] = node;

    link_to_head(cache, node);
    LeaveCriticalSection(&cache->lock);
}

bool cache_lookup(struct Cache* cache,
    const char* domain,
    int ip_version,
    char* ip_buf)
{
    EnterCriticalSection(&cache->lock);
    time_t now = time(NULL);
    uint32_t idx = hash_djb2((const unsigned char*)domain);

    struct CacheEntry* cur = cache->table[idx];
    while (cur) {
        if (strcmp((const char*)cur->domain, domain) == 0) {

            if (cur->expireTime < now) {

                struct CacheEntry* to_free = cur;
                unlink_lru(cache, to_free);
                unlink_bucket_chain(cache, idx, to_free);
                free(to_free);
                LeaveCriticalSection(&cache->lock);
                return false;
            }

            unlink_lru(cache, cur);
            link_to_head(cache, cur);
            if (ip_version == 6 && cur->ipAddr6[0] != '\0') {
                strcpy(ip_buf, (const char*)cur->ipAddr6);
            }
            else {
                strcpy(ip_buf, (const char*)cur->ipAddr);
            }
            LeaveCriticalSection(&cache->lock);
            return true;
        }
        cur = cur->hnext;
    }
    LeaveCriticalSection(&cache->lock);
    return false;
}
void cache_insert_static(struct Cache* cache,
    const char* domain,
    const char* ip4,
    const char* ip6,
    uint32_t ttl)
{
    EnterCriticalSection(&cache->lock);

    uint32_t idx = hash_djb2((const unsigned char*)domain);
    struct CacheEntry* cur = cache->table[idx];
    while (cur) {
        if (strcmp((const char*)cur->domain, domain) == 0) {

            if (ip4 && ip4[0] != '\0') {
                strncpy((char*)cur->ipAddr, ip4, sizeof(cur->ipAddr) - 1);
            }
            if (ip6 && ip6[0] != '\0') {
                strncpy((char*)cur->ipAddr6, ip6, sizeof(cur->ipAddr6) - 1);
            }
            cur->expireTime = time(NULL) + ttl;
            cur->is_static = true;
            unlink_lru(cache, cur);
            link_to_head(cache, cur);
            LeaveCriticalSection(&cache->lock);
            return;
        }
        cur = cur->hnext;
    }

    struct CacheEntry* node = (struct CacheEntry*)malloc(sizeof(struct CacheEntry));
    if (!node) {
        LeaveCriticalSection(&cache->lock);
        return;
    }
    memset(node, 0, sizeof(*node));
    strncpy((char*)node->domain, domain, sizeof(node->domain) - 1);
    if (ip4) {
        strncpy((char*)node->ipAddr, ip4, sizeof(node->ipAddr) - 1);
    }
    if (ip6) {
        strncpy((char*)node->ipAddr6, ip6, sizeof(node->ipAddr6) - 1);
    }
    node->expireTime = time(NULL) + ttl;
    node->is_static = true;
    node->prev = node->next = node->hnext = NULL;

    node->hnext = cache->table[idx];
    cache->table[idx] = node;
    link_to_head(cache, node);

    LeaveCriticalSection(&cache->lock);
}
void cache_validate(struct Cache* cache) {
    EnterCriticalSection(&cache->lock);
    printf("[CACHE] Validating cache...\n");

    int static_count = 0;
    int dynamic_count = 0;

    for (int i = 0; i < CACHE_SIZE; i++) {
        struct CacheEntry* cur = cache->table[i];
        while (cur) {
            if (cur->is_static) {
                static_count++;

                if (strcmp((const char*)cur->ipAddr, "0.0.0.0") != 0) {
                    printf("[WARN] Static rule modified: %s -> %s\n",
                        cur->domain, cur->ipAddr);
                }
            }
            else {
                dynamic_count++;
            }
            cur = cur->hnext;
        }
    }

    printf("[CACHE] Static entries: %d, Dynamic entries: %d\n",
        static_count, dynamic_count);

    LeaveCriticalSection(&cache->lock);
}
