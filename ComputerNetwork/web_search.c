/* web_search.c: Wrapper for one-shot upstream DNS query dispatch. */

#include "web_search.h"
#include "recv_dns.h"
#include<stdio.h>

int do_upstream_query(SOCKET _unused,
	struct sockaddr_in* upstream_addr, int upstream_len,
	uint8_t * query_buf, int query_len,
	uint8_t * response_buf, int* response_len)
	 {

		SOCKET up_sock = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
	if (up_sock == INVALID_SOCKET) {
		printf("[ERROR] create upstream socket failed: %d\n", WSAGetLastError());
		return -2;

	}

		struct sockaddr_in any = { 0 };
	any.sin_family = AF_INET;
	any.sin_addr.s_addr = htonl(INADDR_ANY);
	any.sin_port = htons(0);
	if (bind(up_sock, (struct sockaddr*)&any, sizeof(any)) == SOCKET_ERROR) {
		printf("[ERROR] bind upstream socket failed: %d\n", WSAGetLastError());
		closesocket(up_sock);
		return -2;

	}

		int rc = recv_upstream_response(up_sock,
			query_buf, query_len,
			upstream_addr, upstream_len,
			response_buf, response_len);

		closesocket(up_sock);
	return rc;
	}
