/* web_response.c: Upstream response forwarding and cache write-back. */

#include "web_response.h"
#include "msg_convert.h"
#include <string.h>
#include<winsock2.h>
#pragma comment(lib, "ws2_32.lib")
#include <windows.h>

#include <stdio.h>

void cache_upstream_answer(struct Cache* cache, uint8_t* upstream_pkt, int up_len, uint32_t default_ttl) {
    if (up_len < sizeof(dns_header_t)) return;
    dns_header_t hdr_net;
    memcpy(&hdr_net, upstream_pkt, sizeof(dns_header_t));
    uint16_t qdcount = ntohs(hdr_net.qdcount);
    uint16_t ancount = ntohs(hdr_net.ancount);
    if (qdcount < 1 || ancount < 1) return;

    char domain[512];
    uint16_t qtype, qclass;
    uint8_t* q_end = parse_question(upstream_pkt, up_len, domain, &qtype, &qclass);
    if (!q_end) return;

    uint8_t* ans_ptr = q_end;
    if (ans_ptr + 12 > upstream_pkt + up_len) return;
    uint16_t net_type;
    memcpy(&net_type, ans_ptr + 2, 2);
    uint16_t type = ntohs(net_type);
    if (type != 1) return;
    uint16_t net_rdlen;
    memcpy(&net_rdlen, ans_ptr + 10, 2);
    uint16_t rdlen = ntohs(net_rdlen);
    if (rdlen != 4) return;
    uint32_t net_rdata;
    memcpy(&net_rdata, ans_ptr + 12, 4);
    uint32_t ip = ntohl(net_rdata);
    char ip_str[16];
    snprintf(ip_str, sizeof(ip_str), "%u.%u.%u.%u",
        (ip >> 24) & 0xFF,
        (ip >> 16) & 0xFF,
        (ip >> 8) & 0xFF,
        ip & 0xFF);

    cache_insert(cache, domain, ip_str, "", default_ttl);
    char ip_buf[40];
    if (cache_lookup(cache, domain, 4, ip_buf) && strcmp(ip_buf, "0.0.0.0") == 0) {

        return;
    }

    uint32_t net_ttl;
    memcpy(&net_ttl, ans_ptr + 6, 4);
    uint32_t ttl = ntohl(net_ttl);

    if (ttl < 10) ttl = 10;

    cache_insert(cache, domain, ip_str, "", ttl);
}

int process_upstream_response(uint8_t* upstream_pkt, int up_len,
    id_map_t* map, SOCKET client_sock)
{
    if (up_len < sizeof(dns_header_t)) return -1;

    uint16_t net_up_id;
    memcpy(&net_up_id, upstream_pkt, 2);
    uint16_t up_id = ntohs(net_up_id);

    uint16_t orig_id;
    struct sockaddr_in client_addr;
    if (!id_map_remove(map, up_id, &orig_id, &client_addr)) {
        return -1;
    }

    uint8_t client_buf[MAX_DNS_PACKET_SIZE];
    int client_len;
    build_client_response_from_upstream(upstream_pkt, up_len, orig_id, client_buf, &client_len);

    int sent = sendto(client_sock, (char*)client_buf, (int)client_len, 0,
        (struct sockaddr*)&client_addr, sizeof(client_addr));
    if (sent == SOCKET_ERROR) {
        return -2;
    }

    cache_upstream_answer(&global_cache, upstream_pkt, up_len, 300);

    return 0;
}
