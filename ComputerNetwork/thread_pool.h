/* thread_pool.h: Thread pool types and public operations. */

#ifndef THREAD_POOL_H
#define THREAD_POOL_H

#include <windows.h>
#include <stdbool.h>

typedef void (*task_fn_t)(void*);

typedef struct task_node {
    task_fn_t function;
    void* arg;
    struct task_node* next;
} task_node_t;

typedef struct {
    CRITICAL_SECTION lock;
    CONDITION_VARIABLE notify;
    CONDITION_VARIABLE queue_not_full;

    task_node_t* task_queue_head;
    task_node_t* task_queue_tail;
    int queue_size;
    int queue_max_size;

    HANDLE* threads;
    int num_threads;

    bool shutdown;
} thread_pool_t;

int thread_pool_init(thread_pool_t* pool, int num_threads, int max_queue_size);

int thread_pool_add_task(thread_pool_t* pool, task_fn_t function, void* arg);

int thread_pool_destroy(thread_pool_t* pool);

#endif
