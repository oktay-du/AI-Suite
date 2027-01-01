// Shared desktop and automation entry for the unpacked application.
package main

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
)

func main() {
	// Scope the experimental JIT to this process tree. Never inherit Python paths.
	for _, pair := range os.Environ() {
		key, _, _ := strings.Cut(pair, "=")
		if strings.HasPrefix(strings.ToUpper(key), "PYTHON") {
			os.Unsetenv(key)
		}
	}
	jit := "1"
	if os.Getenv("SUITE_JIT") == "0" {
		jit = "0"
	}
	os.Setenv("PYTHON_JIT", jit)
	self, err := os.Executable()
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	root := filepath.Dir(self)
	args := os.Args[1:]
	if len(args) == 1 && args[0] == "--version" {
		fmt.Println("AI Suite 1.5.5")
		return
	}
	python := os.Getenv("SUITE_PYTHON")
	if runtime.GOOS == "windows" {
		bundled := filepath.Join(root, ".suite-runtime-31411", "Scripts", "python.exe")
		python = bundled
		if _, err := os.Stat(bundled); err != nil {
			fmt.Fprintln(os.Stderr, "Trusted Suite bootstrap missing. Repair required.")
			os.Exit(2)
		}
	}
	if python == "" {
		if runtime.GOOS == "windows" {
			python = filepath.Join(root, ".venv", "Scripts", "python.exe")
		} else {
			python = filepath.Join(root, ".venv", "bin", "python")
		}
	}
	if f, err := os.Stat(python); !filepath.IsAbs(python) || err != nil || !f.Mode().IsRegular() {
		fmt.Fprintln(os.Stderr, "Set SUITE_PYTHON or create .venv beside the launcher. See DESKTOP.md.")
		os.Exit(2)
	}
	script := "suite.py"
	if len(args) == 0 {
		args = []string{"--desktop"}
	}
	switch args[0] {
	case "--desktop", "--check", "--api":
		script = "Start-AI-Suite.py"
	case "--jarvis":
		if len(args) != 1 {
			os.Exit(2)
		}
		script = filepath.Join("qwen4-stack", "orchestrator.py")
		args = nil
	case "--http":
		script = filepath.Join("qwen4-stack", "suite-api.py")
		args = args[1:]
	}
	launch := append([]string{filepath.Join(root, script)}, args...)
	if len(args) == 1 && args[0] == "--runtime-check" {
		launch = args
	}
	cmd := exec.Command(python, append([]string{"-sP", "-B", filepath.Join(root, "scripts", "runtime_select.py")}, launch...)...)
	cmd.Dir = root
	cmd.Stdin = os.Stdin
	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stderr
	if err := cmd.Run(); err != nil {
		if e, ok := err.(*exec.ExitError); ok {
			os.Exit(e.ExitCode())
		}
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
}
