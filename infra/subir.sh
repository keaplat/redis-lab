set -eu
cd /opt
ln -sf libstdc++.so.6.0.34 libstdc++.so.6
ln -sf libzstd.so.1.6.0 libzstd.so.1
export LD_LIBRARY_PATH=/opt
./redis-server --version
ip link set lo up
ip link set eth0 up
ip addr add 10.0.2.15/24 dev eth0
modprobe ext4
mkdir -p /dados
if [ "$1" = novo ] && [ -z "$(blkid /dev/vda 2>/dev/null)" ] ; then
    apk add --no-network --no-progress -q e2fsprogs
    mkfs.ext4 -q /dev/vda
fi
mount -t ext4 /dev/vda /dados
adduser -DH redis
chown redis /opt/node.key
for p in 17379 17380 17381 27379 27380 27381; do
    mkdir -p /dados/$p
    test -f /dados/$p/redis.conf || cp /opt/$p.conf /dados/$p/redis.conf
    chown -R redis /dados/$p
    chmod 700 /dados/$p
    arg=""
    if [ "$p" -gt 20000 ]; then arg=--sentinel; fi
    su -s /bin/sh redis -c "export LD_LIBRARY_PATH=/opt; /opt/redis-server /dados/$p/redis.conf $arg" > /tmp/$p.out 2>&1 &
done
sleep 4
for p in 17379 17380 17381 27379 27380 27381; do
    test -f /tmp/$p.pid || { echo "Falha ao iniciar $p"; exit 1; }
    echo "$p OK"
done
