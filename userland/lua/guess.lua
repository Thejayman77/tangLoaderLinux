return function()
    local secret, tries = math.random(1, 100), 0
    print("Guess my number from 1 to 100. A blank line quits.")
    while true do
        io.write("Your guess? ")
        io.flush()
        local line = io.read()
        if not line or line == "" then return end
        local n = math.tointeger(line)
        if n and n >= 1 and n <= 100 then
            tries = tries + 1
            if n == secret then
                print(("You got it in %d %s!"):format(tries, tries == 1 and "try" or "tries"))
                return
            end
            print(n < secret and "Higher" or "Lower")
        else
            print("Enter a whole number from 1 to 100.")
        end
    end
end
