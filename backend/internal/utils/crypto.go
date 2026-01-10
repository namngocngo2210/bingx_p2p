package utils

import (
	"os"
	"strings"

	"github.com/fernet/fernet-go"
)

// DecryptValue giải mã chuỗi đã được mã hóa bằng Fernet
// Key lấy từ biến môi trường ENCRYPTION_KEY
func DecryptValue(encrypted string) (string, error) {
	keyStr := os.Getenv("ENCRYPTION_KEY")
	// Bỏ dấu ngoặc kép nếu có trong biến môi trường
	keyStr = strings.Trim(keyStr, "\"")

	if keyStr == "" {
		// Nếu không có key, trả về giá trị gốc (không mã hóa)
		return encrypted, nil
	}

	key, err := fernet.DecodeKey(keyStr)
	if err != nil {
		return "", err
	}

	decrypted := fernet.VerifyAndDecrypt([]byte(encrypted), 0, []*fernet.Key{key})
	if decrypted == nil {
		// Nếu decrypt fail, có thể key không đúng hoặc dữ liệu không mã hóa
		// Trả về giá trị gốc
		return encrypted, nil
	}

	// Bỏ dấu ngoặc kép nếu có (giống logic Python)
	result := strings.Trim(string(decrypted), "\"")
	return result, nil
}
