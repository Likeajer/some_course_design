/* local_response.c: Builders for local DNS response packets. */

#define _CRT_SECURE_NO_WARNINGS
#include "local_response.h"
#include "msg_convert.h"
#include <string.h>
#include <windows.h>
#pragma comment(lib, "wsock32.lib")
#include <stdio.h>

void build_local_block_response(uint8_t* client_pkt, int client_len,
    uint8_t* out_buf, int* out_len)
{

    memcpy(out_buf, client_pkt, client_len);

    dns_header_t* hdr = (dns_header_t*)out_buf;
    uint16_t flags = ntohs(hdr->flags);
    flags |= (1 << 15);
    flags |= (1 << 10);
    flags |= (1 << 7);
    flags = (flags & 0xFFF0) | 3;
    hdr->flags = htons(flags);
    hdr->ancount = htons(0);
    hdr->nscount = htons(0);
    hdr->arcount = htons(0);

    *out_len = client_len;
}

void build_local_success_response(uint8_t* client_pkt, int client_len,
    const char* ipv4_str,
    uint8_t* out_buf, int* out_len)
{
    char domain[512];
    uint16_t qtype, qclass;
    uint8_t* q_end = parse_question(client_pkt, client_len, domain, &qtype, &qclass);
    if (!q_end) {
        *out_len = 0;
        return;
    }

    int question_len = q_end - client_pkt;
    memcpy(out_buf, client_pkt, question_len);

    dns_header_t* hdr = (dns_header_t*)out_buf;
    uint16_t flags = ntohs(hdr->flags);
    flags |= (1 << 15);
    flags |= (1 << 10);
    flags |= (1 << 7);
    flags &= 0xFFF0;
    hdr->flags = htons(flags);
    hdr->ancount = htons(1);
    hdr->nscount = htons(0);
    hdr->arcount = htons(0);

    uint8_t* ans_ptr = out_buf + question_len;
    ans_ptr[0] = 0xC0;
    ans_ptr[1] = 0x0C;
    *(uint16_t*)(ans_ptr + 2) = htons(1);
    *(uint16_t*)(ans_ptr + 4) = htons(1);
    *(uint32_t*)(ans_ptr + 6) = htonl(60);
    *(uint16_t*)(ans_ptr + 10) = htons(4);
    unsigned int a, b, c, d;
    sscanf(ipv4_str, "%u.%u.%u.%u", &a, &b, &c, &d);
    uint32_t addr = (a << 24) | (b << 16) | (c << 8) | d;
    *(uint32_t*)(ans_ptr + 12) = htonl(addr);

    *out_len = question_len + 16;
}
