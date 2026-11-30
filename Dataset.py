"""Dataset อ่านจาก prepared/ (เร็ว: memmap ไม่ parse csv ซ้ำ)"""
import numpy as np, pandas as pd, torch  # pyright: ignore[reportMissingImports]
from torch.utils.data import Dataset  # pyright: ignore[reportMissingImports]

class PreparedDataset(Dataset):
    def __init__(self, root, split="train", split_col="split", label_col="status",
                 classes=("GOOD", "SATISFACTORY", "UNSATISFACTORY", "UNACCEPTABLE"),
                 win=15360, hop=15360, normalize=True, random_crop=False):
        df = pd.read_csv(f"{root}/clean_index.csv")
        df = df[df.ok & (df[split_col] == split) & df[label_col].isin(classes)].reset_index(drop=True)
        self.df, self.win, self.hop, self.norm, self.rc = df, win, hop, normalize, random_crop
        self.sig = np.load(f"{root}/signals.npy", mmap_mode="r")
        self.y = df[label_col].map({c: i for i, c in enumerate(classes)}).to_numpy()
        n = self.sig.shape[1]
        self.items = [(i, s) for i in range(len(df)) for s in range(0, n - win + 1, hop)]
    def __len__(self): return len(self.items)
    def __getitem__(self, k):
        i, s = self.items[k]
        if self.rc: s = np.random.randint(0, self.sig.shape[1] - self.win + 1)
        x = np.asarray(self.sig[self.df.mm_idx[i], s:s + self.win], dtype=np.float32)  # (win, 3)
        if self.norm: x = x - x.mean(0)   # ตัด DC ต่อแกน; ไม่ scale เพราะความแรงสั่นคือสัญญาณสำคัญ
        return torch.from_numpy(x.T.copy()), int(self.y[i])