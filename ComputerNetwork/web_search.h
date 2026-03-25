/* web_search.h: Declaration for upstream query API. */

#ifndef WEB_SEARCH_H
#define WEB_SEARCH_H

#include <winsock2.h>
#pragma comment(lib, "ws2_32.lib")
#include <ws2tcpip.h>
#include <stdint.h>

int do_upstream_query(SOCKET sockfd,
    struct sockaddr_in* upstream_addr, int upstream_len,
    uint8_t* query_buf, int query_len,
    uint8_t* response_buf, int* response_len);

#endif
