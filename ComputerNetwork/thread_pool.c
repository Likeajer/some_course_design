/* thread_pool.c: Bounded queue thread pool implementation. */

#include "thread_pool.h"
#include <stdlib.h>

static DWORD WINAPI thread_worker(LPVOID arg) {
    thread_pool_t* pool = (thread_pool_t*)arg;
    while (true) {
        EnterCriticalSection(&pool->lock);
        while (pool->queue_size == 0 && !pool->shutdown) {
            SleepConditionVariableCS(&pool->notify, &pool->lock, INFINITE);
        }
        if (pool->shutdown && pool->queue_size == 0) {
            LeaveCriticalSection(&pool->lock);
            return 0;
        }
        task_node_t* node = pool->task_queue_head;
        if (node) {
            pool->task_queue_head = node->next;
            if (pool->task_queue_tail == node) {
                pool->task_queue_tail = NULL;
            }
            pool->queue_size--;
            if (pool->queue_size == pool->queue_max_size - 1) {
                WakeConditionVariable(&pool->queue_not_full);
            }
        }
        LeaveCriticalSection(&pool->lock);
        if (node) {
            node->function(node->arg);
            free(node);
        }
    }
}

int thread_pool_init(thread_pool_t* pool, int num_threads, int max_queue_size) {
    if (!pool || num_threads <= 0 || max_queue_size <= 0) return -1;
    pool->num_threads = num_threads;
    pool->queue_max_size = max_queue_size;
    pool->queue_size = 0;
    pool->task_queue_head = NULL;
    pool->task_queue_tail = NULL;
    pool->shutdown = false;

    InitializeCriticalSection(&pool->lock);
    InitializeConditionVariable(&pool->notify);
    InitializeConditionVariable(&pool->queue_not_full);

    pool->threads = (HANDLE*)malloc(sizeof(HANDLE) * num_threads);
    if (!pool->threads) {
        DeleteCriticalSection(&pool->lock);
        return -1;
    }

    for (int i = 0; i < num_threads; i++) {
        DWORD tid;
        pool->threads[i] = CreateThread(
            NULL, 0, thread_worker, pool, 0, &tid
        );
        if (pool->threads[i] == NULL) {
            pool->shutdown = true;
            WakeAllConditionVariable(&pool->notify);
            for (int j = 0; j < i; j++) {
                WaitForSingleObject(pool->threads[j], INFINITE);
                CloseHandle(pool->threads[j]);
            }
            free(pool->threads);
            DeleteCriticalSection(&pool->lock);
            return -1;
        }
    }
    return 0;
}

int thread_pool_add_task(thread_pool_t* pool, task_fn_t function, void* arg) {
    EnterCriticalSection(&pool->lock);

    if (pool->shutdown) {
        LeaveCriticalSection(&pool->lock);
        return -1;
    }

    while (pool->queue_size >= pool->queue_max_size) {
        SleepConditionVariableCS(&pool->queue_not_full, &pool->lock, INFINITE);
    }

    task_node_t* node = (task_node_t*)malloc(sizeof(task_node_t));
    if (!node) {
        LeaveCriticalSection(&pool->lock);
        return -1;
    }
    node->function = function;
    node->arg = arg;
    node->next = NULL;

    if (pool->task_queue_tail == NULL) {
        pool->task_queue_head = pool->task_queue_tail = node;
    }
    else {
        pool->task_queue_tail->next = node;
        pool->task_queue_tail = node;
    }
    pool->queue_size++;

    WakeConditionVariable(&pool->notify);

    LeaveCriticalSection(&pool->lock);
    return 0;
}

int thread_pool_destroy(thread_pool_t* pool) {
    if (!pool) return -1;
    EnterCriticalSection(&pool->lock);
    pool->shutdown = true;
    WakeAllConditionVariable(&pool->notify);
    WakeAllConditionVariable(&pool->queue_not_full);
    LeaveCriticalSection(&pool->lock);

    for (int i = 0; i < pool->num_threads; i++) {
        WaitForSingleObject(pool->threads[i], INFINITE);
        CloseHandle(pool->threads[i]);
    }
    free(pool->threads);

    while (pool->task_queue_head) {
        task_node_t* tmp = pool->task_queue_head;
        pool->task_queue_head = tmp->next;
        free(tmp);
    }
    DeleteCriticalSection(&pool->lock);
    return 0;
}
