-- Run before the prompt. Only the trial directory is writable here.
local dir = assert(os.getenv("LIL_LUA"))
assert(_VERSION == "Lua 5.5")
assert(math.maxinteger > 2^40 and math.sqrt(81) == 9)
assert(utf8.len("tangUX") == 6)
local squares = {}
for i = 1, 10 do squares[i] = i*i end
local path = dir .. "/test.txt"
local f = assert(io.open(path, "w"))
assert(f:write(table.concat(squares, " ")))
assert(f:close())
f = assert(io.open(path, "r"))
assert(f:read("a") == "1 4 9 16 25 36 49 64 81 100")
assert(f:close())
assert(os.remove(path))
local co = coroutine.create(function() return 42 end)
local ok, answer = coroutine.resume(co)
assert(ok and answer == 42)
assert(type(dofile(dir .. "/mandel.lua")) == "function")
assert(type(dofile(dir .. "/guess.lua")) == "function")
print("Lua check passed: math, strings, tables, files and coroutines")
