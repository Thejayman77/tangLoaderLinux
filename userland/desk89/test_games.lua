-- Exercise the actual game rules with fixed random seeds and no terminal.
local function rules(file,tests)
    local f=assert(io.open(file))
    f:read("l")
    local src=f:read("a"):match("^(.-)math%.randomseed%(%s*%)")
    f:close()
    assert(load(src.."\nmath.randomseed(89)\n"..tests,file))()
end
rules("userland/desk89/vault",[=[
new()
local function route(goal)
    local todo={{x,y,""}}
    local visited={}
    local j=1
    while j<=#todo do
        local i,k,r=table.unpack(todo[j]);j=j+1
        if map[k][i]==goal then
            for key in r:gmatch(".") do step(dirs[key]) end
            return
        end
        for _,key in ipairs({"a","s","d","w"}) do
            local d=dirs[key]
            local a,b=i+d[1],k+d[2]
            if map[b][a]~="#" and not visited[a+W*b] then
                visited[a+W*b]=true
                todo[#todo+1]={a,b,r..key}
            end
        end
    end
    error("unreachable tile")
end
assert(not step(dirs.w) and oil==190)
for i=1,3 do route("*") end
route(">")
assert(ending and relics==3 and oil>0 and msg:find("escaped"))
new()
oil=1
for _,d in pairs(dirs) do if map[y+d[2]][x+d[1]]=="." then step(d);break end end
assert(ending and oil==0)
print("Vault win, wall, oil and loss passed")
]=])
rules("userland/desk89/haul",[=[
reset()
command("b 1 11")
assert(cash==120 and load()==0)
for i=1,12 do
    local target=loc==1 and 3 or 1
    local item=loc==1 and 4 or 2
    local cost=price[loc][item]
    local count=math.min(10,(cash-fee(target))//cost)
    local expected=cash-fee(target)+count*(price[target][item]-cost)
    command("b "..item.." "..count)
    command("j "..target)
    command("s")
    assert(cash==expected and load()==0)
end
assert(over and cash>=2400)
command("r")
assert(cash==120 and day==0)
print("Starhaul pricing, inventory, final sale, win and restart passed")
]=])
