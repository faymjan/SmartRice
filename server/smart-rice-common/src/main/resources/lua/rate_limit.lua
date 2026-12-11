local key = KEYS[1]
local maxCount = tonumber(ARGV[1])
local ttlSeconds = tonumber(ARGV[2])

local current = redis.call('get', key)
if current and tonumber(current) >= maxCount then
    return 0
end

current = redis.call('incr', key)
if tonumber(current) == 1 then
    redis.call('expire', key, ttlSeconds)
end

return 1
