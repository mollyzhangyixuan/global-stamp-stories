"""重新核对（可选下载）data/邮票.csv 里每枚邮票的图片链接。

用法：
  python3 tools/check_images.py                    # 只核对原图和缩略图能不能打开
  python3 tools/check_images.py --download images  # 同时把原图下载到 images/ 下
  python3 tools/check_images.py --workers 8        # 并发数，默认 8，别调太高

结果写到 data/图片复核.csv（编号, 原图状态, 缩略图状态, 本地文件）。
已有结果（能打开或 404）的编号会跳过，断了可以接着跑；同一编号出现多行时以最后一行为准。
网站对 HEAD 请求会回 405，所以这里用只取 1 个字节的 GET 来判断图片在不在。
"""
import argparse, csv, os, queue, threading, time, urllib.error, urllib.parse, urllib.request

UA = {'User-Agent': 'stamp-image-check/1.0'}
OK = ('200', '206')

def fetch(url, save=None):
    headers = dict(UA)
    if not save:
        headers['Range'] = 'bytes=0-0'
    err = 'ERR'
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=90) as r:
                if save:
                    tmp = save + '.part'
                    with open(tmp, 'wb') as f:
                        while chunk := r.read(1 << 16):
                            f.write(chunk)
                    os.replace(tmp, save)
                return str(r.status)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return '404'
            err = str(e.code)
        except Exception as e:
            err = type(e).__name__
        time.sleep(3 * (attempt + 1))
    return err

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--csv', default='data/邮票.csv')
    ap.add_argument('--out', default='data/图片复核.csv')
    ap.add_argument('--download', metavar='DIR')
    ap.add_argument('--workers', type=int, default=8)
    a = ap.parse_args()
    done = set()
    if os.path.exists(a.out):
        with open(a.out, encoding='utf-8-sig', newline='') as f:
            done = {r['编号'] for r in csv.DictReader(f) if r['原图状态'] in OK + ('404',)}
    rows = [r for r in csv.DictReader(open(a.csv, encoding='utf-8-sig', newline=''))
            if r['原图'] and r['编号'] not in done]
    if a.download:
        os.makedirs(a.download, exist_ok=True)
    new = not os.path.exists(a.out)
    f = open(a.out, 'a', encoding='utf-8-sig' if new else 'utf-8', newline='')
    w = csv.writer(f)
    if new:
        w.writerow(['编号', '原图状态', '缩略图状态', '本地文件'])
    q = queue.Queue()
    for r in rows:
        q.put(r)
    lock = threading.Lock()
    count = [0]

    def work():
        while True:
            try:
                r = q.get_nowait()
            except queue.Empty:
                return
            path = ''
            if a.download:
                ext = os.path.splitext(urllib.parse.urlparse(r['原图']).path)[1] or '.jpg'
                path = os.path.join(a.download, r['编号'] + ext)
            o = fetch(r['原图'], path or None)
            t = fetch(r['缩略图']) if r['缩略图'] else ''
            with lock:
                w.writerow([r['编号'], o, t, path if o in OK else ''])
                count[0] += 1
                if count[0] % 1000 == 0:
                    f.flush()
                    print(count[0], 'of', len(rows), flush=True)

    threads = [threading.Thread(target=work) for _ in range(a.workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    f.close()

if __name__ == '__main__':
    main()
