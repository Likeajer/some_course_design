/* msg_convert.c: DNS packet parse/build helpers for question sections. */

#include "msg_convert.h"
#include <string.h>
#include <windows.h>
#pragma comment(lib, "wsock32.lib")

static void decode_qname(uint8_t* qname_ptr, char* domain_buf) {
    char* p_out = domain_buf;
    uint8_t* p = qname_ptr;
    while (*p) {
        uint8_t len = *p++;
        memcpy(p_out, p, len);
        p_out += len;
        p += len;
        if (*p) {
            *p_out++ = '.';
        }
    }
    *p_out = '\0';
}

uint8_t* parse_question(uint8_t* pkt, int pkt_len,
    char* out_domain, uint16_t* out_qtype, uint16_t* out_qclass)
{
    if (pkt_len < sizeof(dns_header_t)) return NULL;
    dns_header_t hdr;
    memcpy(&hdr, pkt, sizeof(dns_header_t));
    uint16_t qdcount = ntohs(hdr.qdcount);
    if (qdcount < 1) return NULL;

    uint8_t* p = pkt + sizeof(dns_header_t);
    uint8_t* end = pkt + pkt_len;

    decode_qname(p, out_domain);
    while (*p) {
        p += (*p + 1);
        if (p >= end) return NULL;
    }
    p++;

    if (p + 4 > end) return NULL;
    uint16_t net_qtype, net_qclass;
    memcpy(&net_qtype, p, 2);
    memcpy(&net_qclass, p + 2, 2);
    *out_qtype = ntohs(net_qtype);
    *out_qclass = ntohs(net_qclass);

    return (p + 4);
}

void build_upstream_query(uint8_t* client_pkt, int client_len,
    uint16_t up_id,
    uint8_t* out_up_pkt, int* out_len)
{
    memcpy(out_up_pkt, client_pkt, client_len);
    dns_header_t* hdr = (dns_header_t*)out_up_pkt;
    hdr->id = htons(up_id);
    *out_len = client_len;
}

void build_client_response_from_upstream(uint8_t* upstream_pkt, int up_len,
    uint16_t orig_id,
    uint8_t* client_buf, int* client_len)
{
    memcpy(client_buf, upstream_pkt, up_len);
    dns_header_t* hdr = (dns_header_t*)client_buf;
    hdr->id = htons(orig_id);
    *client_len = up_len;
}
