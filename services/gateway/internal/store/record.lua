-- KEYS: card zset, optional IP zset.
-- ARGV: time (ms), card member, IP member, card window (ms), IP window (ms).

local now = tonumber(ARGV[1])
local hour, day = 3600000, 86400000

local function prepare(key, member, window)
  redis.call('ZREM', key, member)
  redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
end

local function count(key, window)
  return redis.call('ZCOUNT', key, '(' .. (now - window), now)
end

local function add(key, member, window)
  redis.call('ZADD', key, now, member)
  redis.call('PEXPIRE', key, window)
end

local card, window = KEYS[1], tonumber(ARGV[4])
prepare(card, ARGV[2], window)

local sum = 0
for _, m in ipairs(redis.call('ZRANGEBYSCORE', card, '(' .. (now - day), now)) do
  sum = sum + tonumber(string.match(m, '^[^|]+'))
end
local res = {count(card, hour), count(card, day), count(card, window), tostring(sum), 0}
add(card, ARGV[2], window)

if KEYS[2] then
  local ipWindow = tonumber(ARGV[5])
  prepare(KEYS[2], ARGV[3], ipWindow)
  res[5] = count(KEYS[2], ipWindow)
  add(KEYS[2], ARGV[3], ipWindow)
end
return res