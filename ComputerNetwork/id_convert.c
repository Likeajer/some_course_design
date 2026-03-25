/* id_convert.c: ID translation table between client IDs and upstream IDs. */

#include "id_convert.h"
#include <stdlib.h>
#include <time.h>
#include <string.h>

static uint16_t next_up_id;

void id_map_init(id_map_t* map) {
    InitializeCriticalSection(&map->lock);
    for (int i = 0; i < ID_MAP_SIZE; i++) {
        map->table[i].used = false;
    }
    srand((unsigned)time(NULL));
    next_up_id = (uint16_t)(rand() & 0xFFFF);
    map->last_used_index = next_up_id;
}

int id_map_insert(id_map_t* map, uint16_t orig_id, struct sockaddr_in client_addr) {
    EnterCriticalSection(&map->lock);

    uint16_t start_index = map->last_used_index;
    uint16_t cand = start_index;

    for (int i = 0; i < ID_MAP_SIZE; i++) {

        cand = (start_index + i) % ID_MAP_SIZE;
        if (!map->table[cand].used) {
            map->table[cand].used = true;
            map->table[cand].up_id = cand;
            map->table[cand].orig_id = orig_id;
            map->table[cand].client_addr = client_addr;
            map->last_used_index = (cand + 1) % ID_MAP_SIZE;
            LeaveCriticalSection(&map->lock);
            return cand;
        }
    }
    LeaveCriticalSection(&map->lock);

    return -1;
}

bool id_map_remove(id_map_t* map, uint16_t up_id,
    uint16_t* orig_id, struct sockaddr_in* client_addr)
{
    EnterCriticalSection(&map->lock);
    if (up_id >= ID_MAP_SIZE) {
        LeaveCriticalSection(&map->lock);
        return false;
    }
    if (!map->table[up_id].used) {
        LeaveCriticalSection(&map->lock);
        return false;
    }
    *orig_id = map->table[up_id].orig_id;
    *client_addr = map->table[up_id].client_addr;
    map->table[up_id].used = false;
    LeaveCriticalSection(&map->lock);
    return true;
}
