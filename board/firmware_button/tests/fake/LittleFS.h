// Stand-in for the flash file system. Files live in memory.
#pragma once
#include <Arduino.h>

class File {
public:
    File() {}
    explicit File(int handle, bool write) : _handle(handle), _write(write) {}
    operator bool() const { return _handle >= 0; }
    long   parseInt();
    float  parseFloat();
    size_t println(unsigned char v)      { return printNumber((unsigned long long)v); }
    size_t println(int v)                { return printNumber((long long)v); }
    size_t println(unsigned int v)       { return printNumber((unsigned long long)v); }
    size_t println(long v)               { return printNumber((long long)v); }
    size_t println(unsigned long v)      { return printNumber((unsigned long long)v); }
    size_t println(long long v)          { return printNumber(v); }
    size_t println(unsigned long long v) { return printNumber(v); }
    size_t println(double v);
    void   close();

private:
    size_t printNumber(long long v);
    size_t printNumber(unsigned long long v);
    int    _handle = -1;
    bool   _write  = false;
    size_t _pos    = 0;
};

class FakeFS {
public:
    bool begin();
    bool format();
    File open(const char *path, const char *mode);
};
extern FakeFS LittleFS;
