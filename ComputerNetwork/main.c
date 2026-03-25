/* main.c: Main entrypoint for the DNS relay service. */

#define _CRT_SECURE_NO_WARNINGS

#include <stdlib.h>
#include <string.h>
#include<stdio.h>
#include <winsock2.h>
#pragma comment(lib, "ws2_32.lib")
#include <ws2tcpip.h>
#include <windows.h>
#include "cache.h"
#include "read_local.h"
#include "local_search.h"
#include "id_convert.h"
#include "local_response.h"
#include "msg_convert.h"
#include "recv_dns.h"
#include "web_search.h"
#include "web_response.h"
#include "thread_pool.h"
#include "handle_dns.h"
#include "log.h"

int debug_level = 2;

struct Cache global_cache;
id_map_t global_id_map;
SOCKET server_sockfd;
struct sockaddr_in upstream_addr;

static void init_upstream(const char* upstream_ip_str, uint16_t port) {
    upstream_addr.sin_family = AF_INET;
    upstream_addr.sin_port = htons(port);
    inet_pton(AF_INET, upstream_ip_str, &upstream_addr.sin_addr);
}

int main(int argc, char* argv[]) {

    const char* local_file = "dns_table.txt";
    const char* up_ip = "8.8.8.8";
    uint32_t default_ttl = 300;

    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "-d") == 0) {
            debug_level = 1;
        }
        else if (strcmp(up_ip, "8.8.8.8") == 0) {
            up_ip = argv[i];
        }
        else {
            local_file = argv[i];
        }
    }

    WSADATA wsaData;
    int wsa_ret = WSAStartup(MAKEWORD(2, 2), &wsaData);
    if (wsa_ret != 0) {
        printf("WSAStartup failed: %d\n", wsa_ret);
        return 1;
    }

    cache_init(&global_cache);
    if (load_local_table(local_file, &global_cache, default_ttl) != 0) {
        printf("Failed to load local table: %s\n", local_file);
    }

    id_map_init(&global_id_map);

    server_sockfd = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (server_sockfd == INVALID_SOCKET) {
        printf("socket() failed: %d\n", WSAGetLastError());
        WSACleanup();
        return 1;
    }
    struct sockaddr_in local_addr;
    memset(&local_addr, 0, sizeof(local_addr));
    local_addr.sin_family = AF_INET;
    local_addr.sin_addr.s_addr = htonl(INADDR_ANY);
    local_addr.sin_port = htons(53);
    if (bind(server_sockfd, (struct sockaddr*)&local_addr, sizeof(local_addr)) == SOCKET_ERROR) {
        printf("bind() failed: %d\n", WSAGetLastError());
        closesocket(server_sockfd);
        WSACleanup();
        return 1;
    }

    init_upstream(up_ip, 53);

    thread_pool_t pool;
    int num_threads = 16;
    int max_queue_size = 8192;
    if (thread_pool_init(&pool, num_threads, max_queue_size) != 0) {
        printf("Failed to initialize thread pool\n");
        closesocket(server_sockfd);
        WSACleanup();
        return 1;
    }

    printf("DNS Relay Server (Windows) started. Upstream: %s, LocalFile: %s\n",
        up_ip, local_file);

    while (1) {
        uint8_t* buf = (uint8_t*)malloc(MAX_DNS_PACKET_SIZE);
        if (!buf) continue;
        struct sockaddr_in client_addr;
        int client_len = sizeof(client_addr);
        int recv_len = recvfrom(server_sockfd, (char*)buf, MAX_DNS_PACKET_SIZE, 0,
            (struct sockaddr*)&client_addr, &client_len);
        if (recv_len == SOCKET_ERROR) {
            free(buf);
            continue;
        }
        task_arg_t* task = (task_arg_t*)malloc(sizeof(task_arg_t));
        if (!task) {
            free(buf);
            continue;
        }
        task->pkt = buf;
        task->pkt_len = recv_len;
        task->client_addr = client_addr;

        if (thread_pool_add_task(&pool, handle_dns_request, task) != 0) {
            LOG(1, "[WARN] Thread pool queue full, rejecting request");

            uint8_t fail_buf[MAX_DNS_PACKET_SIZE];
            memcpy(fail_buf, buf, recv_len);
            dns_header_t* ph = (dns_header_t*)fail_buf;
            uint16_t flags = ntohs(ph->flags);
            flags |= (1 << 15);
            flags &= 0xFFF0;
            flags |= 2;
            ph->flags = htons(flags);
            ph->ancount = htons(0);
            ph->nscount = htons(0);
            ph->arcount = htons(0);
            sendto(server_sockfd, (char*)fail_buf, recv_len, 0,
                (struct sockaddr*)&client_addr, client_len);

            free(buf);
            free(task);
        }
    }

    thread_pool_destroy(&pool);
    cache_destroy(&global_cache);
    closesocket(server_sockfd);
    WSACleanup();
    return 0;
}
