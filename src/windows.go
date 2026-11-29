//go:build windows

package main

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"syscall"
	"unsafe"
)

func main() {
	exe, err := os.Executable()
	if err == nil {
		root := filepath.Dir(exe)
		args := append([]string{"-B", filepath.Join(root, "runtime", "app.py")}, os.Args[1:]...)
		cmd := exec.Command(filepath.Join(root, "runtime", "pythonw.exe"), args...)
		cmd.Dir = filepath.Join(root, "runtime")
		cmd.Stdout, cmd.Stderr = os.Stdout, os.Stderr
		err = cmd.Run()
	}
	if err != nil {
		msg, _ := syscall.UTF16PtrFromString(fmt.Sprintf("Extract the entire ZIP before opening the app.\n%v", err))
		title, _ := syscall.UTF16PtrFromString("GTA VI Early Cheats")
		syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0, uintptr(unsafe.Pointer(msg)), uintptr(unsafe.Pointer(title)), 16)
		os.Exit(1)
	}
}
