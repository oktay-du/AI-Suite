// Launch the local Gradio desktop with the user's existing Suite environment.
package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"unsafe"
)

func fail(message string) {
	title, _ := syscall.UTF16PtrFromString("AI Suite")
	body, _ := syscall.UTF16PtrFromString(message)
	syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0, uintptr(unsafe.Pointer(body)), uintptr(unsafe.Pointer(title)), 16)
	os.Exit(2)
}
func exists(path string) bool {
	f, err := os.Stat(path)
	return err == nil && f.Mode().IsRegular() && filepath.IsAbs(path)
}
func main() {
	// Scope the experimental JIT to this process tree. Never inherit Python paths.
	for _, pair := range os.Environ() {
		key, _, _ := strings.Cut(pair, "=")
		if strings.HasPrefix(strings.ToUpper(key), "PYTHON") {
			os.Unsetenv(key)
		}
	}

	self, err := os.Executable()
	if err != nil {
		os.Exit(2)
	}
	root := filepath.Dir(self)
	if len(os.Args) == 2 && os.Args[1] == "--version" {
		println("AI Suite 1.5.5")
		return
	}
	script := filepath.Join(root, "Start-AI-Suite.py")
	if !exists(script) {
		fail("Run AI-Suite.exe in the existing Suite directory. Start-AI-Suite.py is missing.")
	}
	cli := filepath.Join(root, "AI-Suite-CLI.exe")
	if !exists(cli) {
		fail("Missing AI-Suite-CLI.exe")
	}
	cmd := exec.Command(cli, "--desktop")
	cmd.Dir = root
	cmd.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: 0x08000000}
	if err := cmd.Run(); err != nil {
		fail("Could not start the interface. Check port 7860 and the Suite environment. Run Start-AI-Suite.py --desktop to view details.")
	}
}
