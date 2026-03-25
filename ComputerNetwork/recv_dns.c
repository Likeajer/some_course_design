/* recv_dns.c: Upstream UDP send/receive with timeout and retry control. */

#include "recv_dns.h"
#include <winsock2.h>
#pragma comment(lib, "ws2_32.lib")
#include <ws2tcpip.h>

int recv_upstream_response(SOCKET sockfd,
    uint8_t* query_buf, int query_len,
    struct sockaddr_in* upstream_addr, int upstream_len,
    uint8_t* resp_buf, int* resp_len)
{

    u_long original_mode = 0;
    ioctlsocket(sockfd, FIONBIO, &original_mode);

    u_long non_blocking = 1;
    ioctlsocket(sockfd, FIONBIO, &non_blocking);

    int tries = UPSTREAM_MAX_RETRIES;
    int total_timeout = UPSTREAM_TIMEOUT_SEC * 1000;
    int start_time = GetTickCount();

    while (tries-- > 0) {

        int sent = sendto(sockfd, (const char*)query_buf, query_len, 0,
            (struct sockaddr*)upstream_addr, upstream_len);
        if (sent == SOCKET_ERROR && WSAGetLastError() != WSAEWOULDBLOCK) {
            ioctlsocket(sockfd, FIONBIO, &original_mode);
            return -2;
        }

        int elapsed = GetTickCount() - start_time;
        int remaining = total_timeout - elapsed;
        if (remaining <= 0) break;

        struct timeval tv;
        tv.tv_sec = remaining / 1000;
        tv.tv_usec = (remaining % 1000) * 1000;

        fd_set read_fds;
        FD_ZERO(&read_fds);
        FD_SET(sockfd, &read_fds);

        int rc = select((int)sockfd + 1, &read_fds, NULL, NULL, &tv);
        if (rc == SOCKET_ERROR) {
            ioctlsocket(sockfd, FIONBIO, &original_mode);
            return -2;
        }
        if (rc == 0) continue;

        struct sockaddr_in from;
        int from_len = sizeof(from);
        int n = recvfrom(sockfd, (char*)resp_buf, MAX_DNS_PACKET_SIZE, 0,
            (struct sockaddr*)&from, &from_len);

        if (n > 0) {

            if (from.sin_addr.s_addr == upstream_addr->sin_addr.s_addr &&
                from.sin_port == upstream_addr->sin_port) {
                *resp_len = n;
                ioctlsocket(sockfd, FIONBIO, &original_mode);
                return 0;
            }
        }
    }

    ioctlsocket(sockfd, FIONBIO, &original_mode);
    return -1;
}
