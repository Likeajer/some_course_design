/* id_convert.h: Public APIs for request ID mapping management. */

#ifndef ID_CONVERT_H
#define ID_CONVERT_H

#include <stdint.h>
#include <stdbool.h>
#include <winsock2.h>
#pragma comment(lib, "ws2_32.lib")

#define ID_MAP_SIZE 65536

typedef struct {
    bool used;
    uint16_t up_id;
    uint16_t orig_id;
    struct sockaddr_in client_addr;
} id_map_entry_t;

typedef struct {
    id_map_entry_t table[ID_MAP_SIZE];
    CRITICAL_SECTION lock;
    uint16_t last_used_index;
} id_map_t;

void id_map_init(id_map_t* map);

int id_map_insert(id_map_t* map, uint16_t orig_id, struct sockaddr_in client_addr);

bool id_map_remove(id_map_t* map, uint16_t up_id,
    uint16_t* orig_id_out, struct sockaddr_in* client_addr_out);

#endif
