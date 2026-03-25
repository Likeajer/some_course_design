/* handle_dns.c: Per-request DNS handling workflow for worker threads. */

#include "handle_dns.h"
#include "local_search.h"
#include "local_response.h"
#include "msg_convert.h"
#include "web_search.h"
#include "web_response.h"
#include <winsock2.h>
#pragma comment(lib, "ws2_32.lib")
#include <ws2tcpip.h>
#include <string.h>
#include <stdlib.h>
#include <windows.h>
#include<stdio.h>

static volatile LONG active_upstream_queries = 0;
const int MAX_CONCURRENT_UPSTREAM = 8;

extern struct Cache global_cache;
extern id_map_t global_id_map;
extern SOCKET server_sockfd;
extern struct sockaddr_in upstream_addr;

void handle_dns_request(void* arg) {
    task_arg_t* task = (task_arg_t*)arg;
    uint8_t* client_pkt = task->pkt;
    int client_len = task->pkt_len;
    struct sockaddr_in client_addr = task->client_addr;

    LARGE_INTEGER start, end, freq;
    QueryPerformanceFrequency(&freq);
    QueryPerformanceCounter(&start);

    if (client_len < sizeof(dns_header_t)) {
        free(task->pkt);
        free(task);
        return;
    }
    dns_header_t hdr;
    memcpy(&hdr, client_pkt, sizeof(dns_header_t));
    uint16_t orig_id = ntohs(hdr.id);

    char domain[512];
    uint16_t qtype, qclass;
    uint8_t* q_end = parse_question(client_pkt, client_len, domain, &qtype, &qclass);
    if (!q_end) {
        free(task->pkt);
        free(task);
        return;
    }

    char cached_ip[40];
    local_search_result_t res = local_search(&global_cache, domain, cached_ip);
    QueryPerformanceCounter(&end);
    double perf_time = (end.QuadPart - start.QuadPart) * 1000.0 / freq.QuadPart;
    if (res == STATUS_BLOCK) {

        printf("[STAT] BLOCK: %s\n", domain);

        uint8_t block_buf[MAX_DNS_PACKET_SIZE];
        int block_len;
        build_local_block_response(client_pkt, client_len, block_buf, &block_len);
        int s1 = sendto(server_sockfd, (char*)block_buf, block_len, 0,
            (struct sockaddr*)&client_addr, sizeof(client_addr));
        if (s1 == SOCKET_ERROR)
            printf("[ERROR] sendto(block) failed: %d\n", WSAGetLastError());
        else
            printf("[PERF] Domain: %s, Time: %.2fms (blocked)\n",
                domain, perf_time);
    }
    else if (res == STATUS_LOCAL_HIT) {

        printf("[STAT] CACHE_HIT: %s -> %s\n", domain, cached_ip);

        uint8_t resp_buf[MAX_DNS_PACKET_SIZE];
        int resp_len;
        build_local_success_response(client_pkt, client_len,
            cached_ip, resp_buf, &resp_len);
       int s2 = sendto(server_sockfd, (char*)resp_buf, resp_len, 0,
                (struct sockaddr*)&client_addr, sizeof(client_addr));
            if (s2 == SOCKET_ERROR)
                 printf("[ERROR] sendto(cache hit) failed: %d\n", WSAGetLastError());
            else
                 printf("[PERF] Domain: %s, Time: %.2fms (cache hit)\n",
                    domain, perf_time);
    }
    else {

        if (InterlockedIncrement(&active_upstream_queries) > MAX_CONCURRENT_UPSTREAM) {
            InterlockedDecrement(&active_upstream_queries);

            uint8_t fail_buf[MAX_DNS_PACKET_SIZE];
            memcpy(fail_buf, client_pkt, client_len);
            dns_header_t* ph = (dns_header_t*)fail_buf;
            uint16_t flags = ntohs(ph->flags);
            flags |= (1 << 15);
            flags &= 0xFFF0;
            flags |= 2;
            ph->flags = htons(flags);
            ph->ancount = htons(0);
            ph->nscount = htons(0);
            ph->arcount = htons(0);

            sendto(server_sockfd, (char*)fail_buf, client_len, 0,
                (struct sockaddr*)&client_addr, sizeof(client_addr));

            printf("[WARN] Upstream concurrency limit reached for %s\n", domain);
        }
        else {

            int up_id = id_map_insert(&global_id_map, orig_id, client_addr);
            if (up_id < 0) {

                uint8_t fail_buf[MAX_DNS_PACKET_SIZE];
                memcpy(fail_buf, client_pkt, client_len);
                dns_header_t* ph = (dns_header_t*)fail_buf;
                uint16_t flags = ntohs(ph->flags);
                flags |= (1 << 15);
                flags &= 0xFFF0;
                flags |= 2;
                ph->flags = htons(flags);
                ph->ancount = htons(0);
                ph->nscount = htons(0);
                ph->arcount = htons(0);
                sendto(server_sockfd, (char*)fail_buf, (int)client_len, 0,
                    (struct sockaddr*)&client_addr, sizeof(client_addr));
            }
            else {

                uint8_t up_query[MAX_DNS_PACKET_SIZE];
                int up_len;
                build_upstream_query(client_pkt, client_len, (uint16_t)up_id,
                    up_query, &up_len);

                uint8_t up_resp[MAX_DNS_PACKET_SIZE];
                int up_resp_len;
                int rc = do_upstream_query(0,
                    &upstream_addr, sizeof(upstream_addr),
                    up_query, up_len,
                    up_resp, &up_resp_len);

                InterlockedDecrement(&active_upstream_queries);
                if (rc == 0) {

                    process_upstream_response(up_resp, up_resp_len,
                        &global_id_map, server_sockfd);
                }
                else {

                    uint8_t fail_buf[MAX_DNS_PACKET_SIZE];
                    memcpy(fail_buf, client_pkt, client_len);
                    dns_header_t* ph = (dns_header_t*)fail_buf;
                    uint16_t flags = ntohs(ph->flags);
                    flags |= (1 << 15);
                    flags &= 0xFFF0;
                    flags |= 2;
                    ph->flags = htons(flags);
                    ph->ancount = htons(0);
                    ph->nscount = htons(0);
                    ph->arcount = htons(0);
                    sendto(server_sockfd, (char*)fail_buf, (int)client_len, 0,
                        (struct sockaddr*)&client_addr, sizeof(client_addr));
                    uint16_t dummy_id;
                    struct sockaddr_in dummy_addr;
                    id_map_remove(&global_id_map, (uint16_t)up_id, &dummy_id, &dummy_addr);
                }
            }
        }
    }
    QueryPerformanceCounter(&end);
    double elapsed_ms = (end.QuadPart - start.QuadPart) * 1000.0 / freq.QuadPart;

    printf("[PERF] Domain: %s, Time: %.2fms\n", domain, elapsed_ms);
    free(task->pkt);
    free(task);
}
