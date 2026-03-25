/* local_response.h: Declarations for local DNS response constructors. */

#ifndef LOCAL_RESPONSE_H
#define LOCAL_RESPONSE_H

#include <stdint.h>
#include <sys/types.h>

void build_local_block_response(uint8_t* client_pkt, int client_len,
    uint8_t* out_buf, int* out_len);

void build_local_success_response(uint8_t* client_pkt, int client_len,
    const char* ipv4_str,
    uint8_t* out_buf, int* out_len);

#endif
