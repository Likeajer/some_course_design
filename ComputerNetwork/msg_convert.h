/* msg_convert.h: DNS header layout and packet conversion declarations. */

#ifndef MSG_CONVERT_H
#define MSG_CONVERT_H

#include <stdint.h>
#include <sys/types.h>

#define MAX_DNS_PACKET_SIZE 4096

#pragma pack(push, 1)

typedef struct {
    uint16_t id;
    uint16_t flags;
    uint16_t qdcount;
    uint16_t ancount;
    uint16_t nscount;
    uint16_t arcount;
} dns_header_t;
#pragma pack(pop)

uint8_t* parse_question(uint8_t* pkt, int pkt_len,
    char* out_domain, uint16_t* out_qtype, uint16_t* out_qclass);

void build_upstream_query(uint8_t* client_pkt, int client_len,
    uint16_t up_id,
    uint8_t* out_up_pkt, int* out_len);

void build_client_response_from_upstream(uint8_t* upstream_pkt, int up_len,
    uint16_t orig_id,
    uint8_t* client_buf, int* client_len);

#endif
