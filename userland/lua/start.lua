local dir = assert(os.getenv("LIL_LUA"))
mandel = dofile(dir .. "/mandel.lua")
guess = dofile(dir .. "/guess.lua")
function hello() dofile(dir .. "/hello.lua") end
function help()
    print("  mandel()    Draw a fractal       guess()   Play a number game")
    print("  hello()     Run hello.lua        Ctrl+D    Return to the shell")
    print("  Try an expression like 2^10, or run a script with dofile('my.lua').")
end
print("\n  tangUX   /   Lua workbench")
help()
