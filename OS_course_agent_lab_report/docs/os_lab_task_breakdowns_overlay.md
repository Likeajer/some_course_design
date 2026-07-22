# OSLAB_TASK_BREAKDOWN_OVERLAY_V1

This overlay is curated by the project team. `oslab-guide-extract` should prefer these cards over the raw PDF text when resolving lab tasks. Each card is designed to make the generated prompt show problem decomposition ability, not just ask the agent to "do LABx".

## Global Audit Submission Contract For Star-Star Tasks

Applies to every `**` and `***` task.

Prompt record requirements:
1. Preserve the user-facing task request.
2. Preserve the decomposition sent to long: goal, subproblems, implementation plan, acceptance checks, and evidence plan.
3. Preserve preflight/postflight/release gate summaries.

Manual terminal verification requirements:
1. Compile and run in a real terminal, not only in chat.
2. Save compile log, run log, command list, and environment/version information.
3. For final submission, provide screenshots or screenshot placeholders with exact commands and expected visible output.

OS principle analysis requirements:
1. Explain the observed output using operating system concepts.
2. Distinguish expected behavior, measured behavior, and limitations.
3. Cite evidence paths rather than copying full logs.

Default long-side evidence fields:
- `changed_files`: source files, build scripts, analysis files.
- `commands`: exact compile/run/test commands and exit codes.
- `build.log_ref`: non-empty compile log with `EXIT_CODE=0` and `COMPILE_SUCCESS` for successful builds.
- `tests.log_ref`: non-empty run/test log.
- `evidence_paths`: source, compile log, run log, analysis, and any generated outputs.

## TASK_BREAKDOWN LAB0-T1 (6.1) - Exception Trigger And Kernel Intervention
aliases: LAB0-T1, LAB0 T1, LAB0 6.1, 6.1, exception trigger
star: *

Goal:
Create a small user-space program that intentionally triggers a memory access exception, then observe how the OS/kernel reports or terminates it.

Problem decomposition prompt:
1. Identify the exception trigger: null pointer dereference or illegal memory access.
2. Keep the program minimal and auditable.
3. Compile with warnings enabled.
4. Run the program and capture signal/exit behavior.
5. Explain how user-mode exception traps into kernel handling and becomes a signal or process termination.

Acceptance checks:
1. Source code contains intentional exception trigger.
2. Compile command succeeds or intentionally reports expected warning with explanation.
3. Run log shows segmentation fault / signal / non-zero exit status.
4. Analysis connects CPU exception, kernel trap handling, and process signal delivery.

Evidence required:
- source file
- compile.log
- run.log
- analysis.md

## TASK_BREAKDOWN LAB0-T2 (6.2) - Sleep And Persistent I/O
aliases: LAB0-T2, LAB0 T2, LAB0 6.2, 6.2, sleep persistent io
star: **

Goal:
Demonstrate sleep/timer behavior and persistent file I/O by writing observable output before/after sleeping and verifying persisted content.

Problem decomposition prompt:
1. Use `sleep()` or `nanosleep()` to create a measurable delay.
2. Record timestamps before and after sleep.
3. Write output to a file and flush/close it to make persistence visible.
4. Re-open/read/stat the file to verify persisted data.
5. Explain blocking sleep, scheduler handoff, timer wakeup, file descriptor buffering, and filesystem persistence.

Acceptance checks:
1. Measured delay is close to requested sleep duration.
2. Output file exists and contains expected text.
3. Compile log is non-empty and successful.
4. Run/test log includes timestamps, file verification, and exit code.
5. Because this is `**`, prompt record, terminal verification, and OS principle analysis must be included.

Evidence required:
- source file
- compile.log with COMPILE_SUCCESS
- run.log/test.log
- generated output file
- prompt_record.md
- terminal_verification.md
- os_principle_analysis.md

## TASK_BREAKDOWN LAB0-T3 (6.3) - Concurrency, Asynchrony, Sharing, Persistence
aliases: LAB0-T3, LAB0 T3, LAB0 6.3, 6.3, concurrency async sharing persistence
star: ***

Goal:
Build one integrated demonstration covering concurrent execution, asynchronous events, shared state, and persistent I/O.

Problem decomposition prompt:
1. Use threads or processes to demonstrate concurrency.
2. Use signal/alarm/timer or non-blocking behavior to demonstrate asynchrony.
3. Use shared memory/global shared state/mutex-protected data to demonstrate sharing.
4. Write and verify a file to demonstrate persistence.
5. Add clear labeled output for each of the four features.
6. Explain race risks and why synchronization is or is not needed.

Acceptance checks:
1. Output clearly labels concurrency, asynchrony, sharing, and persistence.
2. Shared data result is deterministic or race behavior is explicitly analyzed.
3. Persistent output file is verified.
4. `***` audit package includes prompt record, terminal verification, screenshots/placeholders, and OS principle analysis.

Evidence required:
- source file
- compile.log with COMPILE_SUCCESS
- run.log
- output file
- prompt_record.md
- terminal_verification.md
- os_principle_analysis.md

## TASK_BREAKDOWN LAB1-T1 (7.1) - Directory Traversal And File Name Display
aliases: LAB1-T1, LAB1 T1, LAB1 7.1, 7.1, directory traversal
star: *

Goal:
Traverse a directory and print file names with basic metadata.

Problem decomposition prompt:
1. Use `opendir/readdir/closedir` or equivalent APIs.
2. Skip or label `.` and `..` deliberately.
3. Optionally use `stat/lstat` to print type/size.
4. Capture terminal output and explain directory entries.

Acceptance checks:
1. Program lists files in a chosen directory.
2. Handles nonexistent directory gracefully.
3. Run log captures output and exit code.

Evidence required:
- source file
- compile.log
- run.log
- analysis.md

## TASK_BREAKDOWN LAB1-T2 (7.2) - Sleep System Call Observable Behavior
aliases: LAB1-T2, LAB1 T2, LAB1 7.2, 7.2, sleep syscall
star: **

Goal:
Observe `sleep`/`nanosleep` behavior through timestamps and elapsed time measurement.

Problem decomposition prompt:
1. Record monotonic time before sleep.
2. Sleep for a target duration, usually 5 seconds.
3. Record time after sleep and calculate elapsed time.
4. Capture output in run log.
5. Explain system call blocking, timer interrupt/wakeup, and scheduler behavior.

Acceptance checks:
1. Elapsed time is within reasonable tolerance of target duration.
2. Compile log is non-empty and successful.
3. Test log includes timestamps, elapsed value, and exit code.
4. `**` audit package includes prompt record, terminal verification, and OS principle analysis.

Evidence required:
- source file
- compile.log with COMPILE_SUCCESS
- run.log/test.log
- prompt_record.md
- terminal_verification.md
- os_principle_analysis.md

## TASK_BREAKDOWN LAB1-T3 (7.3) - Call Stack Chain Printing
aliases: LAB1-T3, LAB1 T3, LAB1 7.3, 7.3, call stack
star: ***

Goal:
Print or reconstruct nested function call stack information in a controlled user-space program.

Problem decomposition prompt:
1. Create several nested functions, for example `main -> a -> b -> c`.
2. Print frame addresses, return addresses, or use `backtrace()` when available.
3. Compile with flags that preserve frame pointers if needed, such as `-fno-omit-frame-pointer`.
4. Compare printed stack order with expected call chain.
5. Explain stack frames, return addresses, ABI/frame pointer behavior, and compiler optimization effects.

Acceptance checks:
1. Run output shows a recognizable call chain.
2. Compile flags are documented.
3. Analysis explains why stack layout may vary by compiler/optimization.
4. `***` audit package includes prompt record, terminal verification, and OS principle analysis.

Evidence required:
- source file
- compile.log with COMPILE_SUCCESS
- run.log
- prompt_record.md
- terminal_verification.md
- os_principle_analysis.md

## TASK_BREAKDOWN LAB5-T1 (11.1) - Process Management System Calls
aliases: LAB5-T1, LAB5 T1, LAB5 11.1, 11.1, process management syscalls
star: *

Goal:
Demonstrate process management system calls such as `fork`, `getpid`, `getppid`, `wait`, and exit status handling.

Problem decomposition prompt:
1. Fork a child process.
2. Print parent/child PIDs and PPIDs.
3. Make parent wait for child and capture exit status.
4. Explain parent-child relationship and process lifecycle.

Acceptance checks:
1. Output identifies parent and child processes.
2. Parent waits and reports child exit status.
3. Run log captures process IDs and exit code.

Evidence required:
- source file
- compile.log
- run.log
- analysis.md

## TASK_BREAKDOWN LAB5-T2 (11.2) - Logical Short-Circuit And Process Tree Counting
aliases: LAB5-T2, LAB5 T2, LAB5 11.2, 11.2, fork short circuit process tree
star: *

Goal:
Analyze how `fork() && fork() || fork()` expands into multiple processes and outputs.

Problem decomposition prompt:
1. Write a program that evaluates the expression and prints PID/PPID and branch observations.
2. Predict the process tree before running.
3. Run and count total processes/prints.
4. Explain C short-circuit evaluation and `fork()` return values in parent/child.
5. Note argument evaluation/order subtleties if counters are used in printf helpers.

Acceptance checks:
1. Predicted process count is compared with measured output.
2. Process tree is documented.
3. Analysis explains `&&`, `||`, parent return PID, and child return 0.

Evidence required:
- source file
- compile.log
- run.log
- process_tree_analysis.md

## TASK_BREAKDOWN LAB5-T3 (11.3) - Multithread vs Multiprocess Performance Comparison
aliases: LAB5-T3, LAB5 T3, LAB5 11.3, 11.3, thread process performance
star: **

Goal:
Compare similar CPU-bound work implemented with multiple threads and multiple processes.

Problem decomposition prompt:
1. Implement a thread version using pthreads.
2. Implement a process version using fork/wait.
3. Keep workload comparable across both versions.
4. Measure elapsed time, CPU time, max RSS, minor page faults, and context switches with `/usr/bin/time -v`.
5. Explain address space sharing, fork overhead, copy-on-write, TLB/cache effects, and scheduling.

Acceptance checks:
1. Both versions compile cleanly.
2. Both versions complete comparable work and print results.
3. Run logs contain `/usr/bin/time -v` metrics.
4. Analysis compares metrics and explains them with OS principles.
5. `**` audit package includes prompt record, terminal verification, and OS principle analysis.

Evidence required:
- mt source
- mp source
- compile logs with COMPILE_SUCCESS
- time logs for both versions
- prompt_record.md
- terminal_verification.md
- os_principle_analysis.md

## TASK_BREAKDOWN LAB6-T1 (12.1) - Large File Write Stress Test
aliases: LAB6-T1, LAB6 T1, LAB6 12.1, 12.1, large file write
star: *

Goal:
Write a large file, verify size/content, and observe file-system write behavior.

Problem decomposition prompt:
1. Generate deterministic data blocks.
2. Write enough data to stress buffering and filesystem allocation.
3. Flush/close/fsync when appropriate.
4. Verify file size and sample content.
5. Explain buffering, page cache, filesystem allocation, and persistence.

Acceptance checks:
1. File is created with expected size.
2. Verification reads back expected data.
3. Run log includes size/stat and exit code.

Evidence required:
- source/script
- compile.log if compiled
- run.log
- generated file metadata
- analysis.md

## TASK_BREAKDOWN LAB6-T2 (12.2) - Deep Directory Tree Generation And Verification
aliases: LAB6-T2, LAB6 T2, LAB6 12.2, 12.2, deep directory tree
star: **

Goal:
Create a deep directory tree, create/read/delete a leaf file, traverse/verify the path, and handle common filesystem errors.

Problem decomposition prompt:
1. Create a base directory first, then iteratively create 20 nested levels.
2. At the leaf, create a file, write content, close it, reopen and verify content.
3. Traverse or stat each directory level to prove the tree exists.
4. Test error paths: missing intermediate directory (`ENOENT`), existing directory (`EEXIST`), and overly long path (`ENAMETOOLONG`) when feasible.
5. Clean up or explicitly document retained evidence directory.
6. Explain path lookup, directory entries, inode metadata, and error propagation.

Acceptance checks:
1. 20-level path exists and is verified.
2. Leaf file content round-trip succeeds.
3. At least two error cases are tested and logged.
4. Compile/run logs are non-empty and include exit code.
5. `**` audit package includes prompt record, terminal verification, and OS principle analysis.

Evidence required:
- source/script
- compile.log with COMPILE_SUCCESS if compiled
- run.log/test.log
- tree verification output
- prompt_record.md
- terminal_verification.md
- os_principle_analysis.md

## TASK_BREAKDOWN LAB6-T3 (12.3) - stat Metadata Read And Cross-Check
aliases: LAB6-T3, LAB6 T3, LAB6 12.3, 12.3, stat metadata
star: **

Goal:
Use `stat`/`lstat` to read file metadata and cross-check it against expected file operations.

Problem decomposition prompt:
1. Create one or more files/directories with known content and permissions.
2. Call `stat` and print mode, size, inode, timestamps, link count, and type.
3. Cross-check size and type with shell commands or programmatic reads.
4. Include symlink behavior with `lstat` if suitable.
5. Explain inode metadata, directory entries, file types, and timestamp semantics.

Acceptance checks:
1. Program prints key metadata fields.
2. Size/type checks match expected values.
3. Run log includes command/output/exit code.
4. `**` audit package includes prompt record, terminal verification, and OS principle analysis.

Evidence required:
- source file
- compile.log with COMPILE_SUCCESS
- run.log/test.log
- metadata cross-check output
- prompt_record.md
- terminal_verification.md
- os_principle_analysis.md

## TASK_BREAKDOWN LAB7-T1 (13.1) - System V/POSIX IPC Comprehensive Experiment
aliases: LAB7-T1, LAB7 T1, LAB7 13.1, 13.1, System V IPC, IPC comprehensive
star: *

Goal:
Demonstrate four IPC mechanisms: pipe, shared memory, semaphore, and message queue. The implementation may use POSIX IPC equivalents when the task environment is Linux user space.

Problem decomposition prompt:
1. Pipe: fork child writes a message, parent reads and waits.
2. Shared memory: create shared memory, map it, child writes, parent reads, cleanup.
3. Semaphore: child posts and parent waits, proving synchronization.
4. Message queue: child sends and parent receives a message, cleanup queue.
5. Compile with required libraries such as `-lrt` if needed.
6. Explain IPC data path, synchronization semantics, lifecycle cleanup, and resource naming.

Acceptance checks:
1. Four labeled outputs appear: PIPE, SHM, SEM, MQ.
2. All IPC resources are closed/unlinked or cleanup is documented.
3. Compile and run logs are present.
4. Analysis compares data transfer vs synchronization roles.

Evidence required:
- source file
- compile.log
- run.log
- ipc_analysis.md

## TASK_BREAKDOWN LAB7-T2 (13.2) - Signal Based Asynchronous Notification
aliases: LAB7-T2, LAB7 T2, LAB7 13.2, 13.2, signal async notification
star: **

Goal:
Use POSIX signals to demonstrate asynchronous notification between processes.

Problem decomposition prompt:
1. Parent installs a signal handler with `sigaction`.
2. Child sends a signal to parent using `kill()` after a short delay.
3. Parent waits with `pause`, `sigsuspend`, or controlled polling.
4. Capture signal number, sender PID, and observed handler output.
5. Explain asynchronous delivery, signal handler restrictions, race avoidance, and process notification semantics.

Acceptance checks:
1. Signal handler executes and logs expected message.
2. Parent/child synchronization avoids missed-signal races.
3. Compile/run logs include exit codes.
4. `**` audit package includes prompt record, terminal verification, and OS principle analysis.

Evidence required:
- source file
- compile.log with COMPILE_SUCCESS
- run.log/test.log
- prompt_record.md
- terminal_verification.md
- os_principle_analysis.md

## TASK_BREAKDOWN LAB7-T3 (13.3) - Simple Shell With Pipe Support
aliases: LAB7-T3, LAB7 T3, LAB7 13.3, 13.3, simple shell pipe
star: **

Goal:
Implement a simple shell that can execute external commands and support one or more pipelines.

Problem decomposition prompt:
1. Read a command line from stdin or scripted test input.
2. Parse command arguments and detect `|` pipe separators.
3. For simple commands, fork and exec with `execvp`, parent waits.
4. For pipelines, create pipes, fork each stage, wire stdin/stdout with `dup2`, close unused FDs, and wait for all children.
5. Include built-in `exit` and clear error handling for invalid commands.
6. Test with commands such as `echo hello`, `echo hello | wc -c`, and `printf 'a\nb\n' | grep b | wc -l` if multi-stage is supported.
7. Explain shell process creation, file descriptor inheritance, pipe buffering, `dup2`, and wait/reap behavior.

Acceptance checks:
1. Simple command execution works.
2. Pipeline output is correct for at least one test.
3. Invalid command is handled without crashing.
4. File descriptors are closed correctly enough to avoid hangs.
5. Compile/run/test logs include exit codes.
6. `**` audit package includes prompt record, terminal verification, and OS principle analysis.

Evidence required:
- source file
- compile.log with COMPILE_SUCCESS
- scripted test log
- prompt_record.md
- terminal_verification.md
- os_principle_analysis.md
