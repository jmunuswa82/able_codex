# Security policy

ABLE Codex is an early-stage developer tool. Run check configurations only from repositories you trust. Review every command before using `--allow-exec`; checks execute with the permissions of your Python process. Running an untrusted repository's test suite is arbitrary code execution.

Provider calls are opt-in. Select only files you have permission to disclose. The framework omits common sensitive filenames and checks selected files for a small set of credential patterns, but it cannot guarantee that private information is absent. The provider may inherit local account settings, environment variables, hooks and tools. Prompt text and a temporary working directory are not sandbox guarantees. Use the provider's supported isolation controls and an appropriately restricted account.

Reports do not include subprocess output by default. Selecting provider response output may store sensitive material in the report. Keep reports local until reviewed. File scans are bounded and heuristic, not a replacement for dedicated SAST, dependency, malware or secret scanning. Local commands time out, but descendant process termination is not guaranteed on all platforms.

For suspected vulnerabilities, use GitHub's private vulnerability reporting if its availability is confirmed. Otherwise open an issue requesting a private disclosure channel without including exploit details or secrets.
