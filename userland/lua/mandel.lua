-- Interactive: mandel() or mandel(40, 16). Use integers on the RV32 core.
return function(width, height)
    width, height = width or 92, height or 23
    assert(width >= 2 and width <= 126 and height >= 2 and height <= 29)
    local scale, shades = 4096, " .,:;irsXA253hMHGS#9B&@"
    local row = {}
    for j = 0, height - 1 do
        local b = (j * 2 * scale) // (height - 1) - scale
        for i = 0, width - 1 do
            local a = (i * 3 * scale) // (width - 1) - 2 * scale
            local x, y, n = 0, 0, 1
            while n < #shades and x*x + y*y <= 4*scale*scale do
                x, y = (x*x-y*y)//scale+a, (2*x*y)//scale+b
                n = n+1
            end
            row[i+1] = shades:sub(n,n)
        end
        print(table.concat(row))
    end
end
