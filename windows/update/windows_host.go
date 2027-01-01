// A self-contained Windows console host. Build in an isolated folder with build_exe.py.
package main

import (
	"archive/zip"
	"bytes"
	_ "embed"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
)

//go:embed runtime.zip
var payload []byte

func extract(dir string, f *zip.File) error {
	if !filepath.IsLocal(f.Name) || !f.Mode().IsRegular() {
		return fmt.Errorf("invalid package path")
	}
	dst := filepath.Join(dir, f.Name)
	if err := os.MkdirAll(filepath.Dir(dst), 0700); err != nil {
		return err
	}
	in, err := f.Open()
	if err != nil {
		return err
	}
	defer in.Close()
	out, err := os.OpenFile(dst, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	if err != nil {
		return err
	}
	_, err = io.Copy(out, in)
	closed := out.Close()
	if err != nil {
		return err
	}
	return closed
}

func run() (int, error) {
	self, err := os.Executable()
	if err != nil {
		return 2, err
	}
	dir, err := os.MkdirTemp("", "AI-Suite-")
	if err != nil {
		return 2, err
	}
	defer func() {
		if os.RemoveAll(dir) != nil {
			fmt.Fprintln(os.Stderr, "Check temporary directory:", dir)
		}
	}()
	z, err := zip.NewReader(bytes.NewReader(payload), int64(len(payload)))
	if err != nil {
		return 2, err
	}
	for _, f := range z.File {
		if err = extract(dir, f); err != nil {
			return 2, err
		}
	}
	args := []string{"-s", "-P", "-B", "-X", "utf8", filepath.Join(dir, "suite.pyz"), self}
	cmd := exec.Command(filepath.Join(dir, "python.exe"), append(args, os.Args[1:]...)...)
	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stderr
	cmd.Stdin = os.Stdin
	if err = cmd.Run(); err != nil {
		if status, ok := err.(*exec.ExitError); ok {
			return status.ExitCode(), nil
		}
		return 2, err
	}
	return 0, nil
}

func main() {
	// Scope the experimental JIT to this process tree. Never inherit Python paths.
	for _, pair := range os.Environ() {
		key, _, _ := strings.Cut(pair, "=")
		if strings.HasPrefix(strings.ToUpper(key), "PYTHON") {
			os.Unsetenv(key)
		}
	}
	os.Setenv("PYTHON_JIT", "1")
	code, err := run()
	if err != nil {
		fmt.Fprintln(os.Stderr, "AI Suite: Startup error:", err)
	}
	if code != 0 && len(os.Args) == 1 {
		fmt.Println("Press Enter to close.")
		fmt.Scanln()
	}
	os.Exit(code)
}
