/* handle_dns.h: Task model and DNS handler entry declaration. */

#ifndef HANDLE_DNS_H
#define HANDLE_DNS_H

#include <stdint.h>
#include <winsock2.h>
#pragma comment(lib, "ws2_32.lib")
#include "cache.h"
#include "id_convert.h"

typedef struct {
    uint8_t* pkt;
    int pkt_len;
    struct sockaddr_in client_addr;
} task_arg_t;

void handle_dns_request(void* arg);

#endif
