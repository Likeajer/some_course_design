/* read_local.c: Loader for local static DNS rules from text file. */

#define _CRT_SECURE_NO_WARNINGS
#include "read_local.h"
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "log.h"
#include "cache.h"

int load_local_table(const char* filename, struct Cache* cache, uint32_t ttl) {
    FILE* fp = fopen(filename, "r");
    if (!fp) {
        LOG(1, "[ERROR] Failed to open local table: %s", filename);
        return -1;
    }
    LOG(1, "[INFO] Loading local DNS table from: %s", filename);
    int count = 0;
    char line[1024];
    while (fgets(line, sizeof(line), fp)) {

        char* p = strchr(line, '\r');
        if (p) *p = '\0';
        p = strchr(line, '\n');
        if (p) *p = '\0';

        char* start = line;
        while (*start == ' ' || *start == '\t') start++;
        if (*start == '\0' || *start == '#') continue;

        char ip[40] = { 0 };
        char domain[512] = { 0 };
        if (sscanf(start, "%39s %511s", ip, domain) != 2) continue;

        cache_insert(cache, domain, ip, "", ttl);
        if (sscanf(start, "%39s %511s", ip, domain) == 2) {

            cache_insert_static(cache, domain, ip, "", 31536000);
        }
    }

    fclose(fp);
    LOG(1, "[INFO] Loaded %d DNS records from %s", count, filename);
    return 0;
}
