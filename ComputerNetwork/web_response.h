/* web_response.h: Declarations for upstream response processing helpers. */

#ifndef WEB_RESPONSE_H
#define WEB_RESPONSE_H

#include <stdint.h>
#include <winsock2.h>
#pragma comment(lib, "ws2_32.lib")

#include <ws2tcpip.h>
#include "id_convert.h"
#include "cache.h"

int process_upstream_response(uint8_t* upstream_pkt, int up_len,
    id_map_t* map, SOCKET client_sock);

void cache_upstream_answer(struct Cache* cache, uint8_t* upstream_pkt, int up_len, uint32_t default_ttl);

#endif
