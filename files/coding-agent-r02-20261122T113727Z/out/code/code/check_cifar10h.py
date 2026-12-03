"""Sanity checks on CIFAR-10H alignment with the CIFAR-10 test labels and on the CNN outputs -> results/cifar10h_checks.json"""
import sys, json, numpy as np
P = np.load(sys.argv[1]); H = np.load(sys.argv[2]); out = {}
lab = P['labels']; p = P['probs']
out['h_argmax_equals_label'] = float((H.argmax(1) == lab).mean())
out['cnn_accuracy'] = float((p.argmax(1) == lab).mean())
out['cnn_argmax_equals_h_argmax'] = float((p.argmax(1) == H.argmax(1)).mean())
out['h_zero_fraction'] = float((H == 0).mean()); out['h_unanimous_fraction'] = float((H.max(1) == 1).mean())
out['h_rows_sum_to_one_maxdev'] = float(np.abs(H.sum(1) - 1).max())
out['cnn_median_max_prob'] = float(np.median(p.max(1))); out['cnn_min_prob_min'] = float(p.min())
out['cnn_frac_entries_below_1e-6'] = float((p < 1e-6).mean())
out['mean_l2_dist_cnn_vs_human'] = float(np.sqrt(((p - H) ** 2).sum(1)).mean())
json.dump(out, open(sys.argv[3], 'w'), indent=1); print(json.dumps(out, indent=1))
