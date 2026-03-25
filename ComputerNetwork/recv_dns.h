/* recv_dns.h: Declaration of upstream receive helper constants and API. */

#ifndef RECV_DNS_H
#define RECV_DNS_H

#include <stdint.h>
#include <sys/types.h>
#include <winsock2.h>
#pragma comment(lib, "ws2_32.lib")
#include <ws2tcpip.h>

#define UPSTREAM_TIMEOUT_SEC 2
#define UPSTREAM_MAX_RETRIES 2
#define MAX_DNS_PACKET_SIZE 4096

int recv_upstream_response(SOCKET sockfd,
    uint8_t* query_buf, int query_len,
    struct sockaddr_in* upstream_addr, int upstream_len,
    uint8_t* resp_buf, int* resp_len);

#endif
