"""核对（可选下载）data/邮票.csv 里每枚邮票的 WNS 图片。

用法：
  python3 tools/check_images.py                    # 只核对原图和缩略图链接是否存在
  python3 tools/check_images.py --download images  # 同时把原图下载到 images/<编号>.jpg

结果写到 data/图片核验.csv（编号, 原图状态, 缩略图状态, 本地文件）。
已有结果（200 或 404）的编号会跳过，断了可以接着跑；同一编号出现多行时以最后一行为准。默认每秒约 4 个请求，别调太快。
"""
import argparse, csv, os, time, urllib.request, urllib.error

UA = {'User-Agent': 'stamp-image-check/1.0'}

def status(url, save=None):
    req = urllib.request.Request(url, headers=UA, method='GET' if save else 'HEAD')
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                if save:
                    tmp = save + '.part'
                    with open(tmp, 'wb') as f:
                        while chunk := r.read(1 << 16):
                            f.write(chunk)
                    os.replace(tmp, save)
                return str(r.status)
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return str(e.code)
            err = str(e.code)
        except Exception as e:
            err = type(e).__name__
        time.sleep(2 * (attempt + 1))
    return err

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--csv', default='data/邮票.csv')
    ap.add_argument('--out', default='data/图片核验.csv')
    ap.add_argument('--download', metavar='DIR')
    ap.add_argument('--delay', type=float, default=0.25)
    a = ap.parse_args()
    done = set()
    if os.path.exists(a.out):
        with open(a.out, encoding='utf-8-sig', newline='') as f:
            done = {r['编号'] for r in csv.DictReader(f) if r['原图状态'] in ('200', '404')}
    rows = list(csv.DictReader(open(a.csv, encoding='utf-8-sig', newline='')))
    new = not os.path.exists(a.out)
    if a.download:
        os.makedirs(a.download, exist_ok=True)
    with open(a.out, 'a', encoding='utf-8-sig' if new else 'utf-8', newline='') as f:
        w = csv.writer(f)
        if new:
            w.writerow(['编号', '原图状态', '缩略图状态', '本地文件'])
        for n, r in enumerate(rows, 1):
            num = r['编号']
            if num in done:
                continue
            path = os.path.join(a.download, num + '.jpg') if a.download else ''
            o = status(r['原图'], path or None)
            t = status(r['缩略图'])
            w.writerow([num, o, t, path if o == '200' else ''])
            f.flush()
            if n % 500 == 0:
                print(n, 'of', len(rows))
            time.sleep(a.delay)

if __name__ == '__main__':
    main()
