"""Offline tests: never call the real printing queue."""
import json, tempfile, os, subprocess, unittest
from pathlib import Path
from unittest.mock import patch
import fitz
import helper

class NativeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.src=self.root/'synthetic.pdf'
        self.out=self.root/'cropped.pdf'
        doc=fitz.open();p=doc.new_page(width=842,height=595)
        p.draw_rect(fitz.Rect(30,25,280,450),color=(0,0,0))
        p.insert_text((80,100),'TEST ONLY - NO DELIVERY',fontsize=12)
        doc.new_page().insert_text((25,25),'DO NOT PRINT')
        doc.save(self.src);doc.close()
        self.store=patch.object(helper,'STORE',self.root);self.store.start()
        self.profile=patch.object(helper,'check_profile');self.profile.start()
        self.raster=patch.object(helper,'raster',return_value='1 page synthetic');self.raster.start()
    def tearDown(self):
        self.raster.stop();self.profile.stop();self.store.stop();self.tmp.cleanup()
    def test_crop_first_page_and_dimensions(self):
        m=helper.prepare(self.src,self.out,'auto')
        with fitz.open(self.out) as out:
            self.assertEqual(out.page_count,1)
            self.assertAlmostEqual(out[0].rect.width,295.92,places=2)
            self.assertAlmostEqual(out[0].rect.height,451.92,places=2)
            self.assertIn('TEST ONLY',out[0].get_text())
            self.assertNotIn('DO NOT PRINT',out[0].get_text())
        self.assertEqual(m['pages'],1)
    def test_single_submission_and_recrop_duplicate(self):
        helper.prepare(self.src,self.out,'auto')
        with patch.object(helper.subprocess,'run') as run:
            run.side_effect=[subprocess.CompletedProcess([],0,'',''),subprocess.CompletedProcess([],0,'job-TEST','')]
            helper.submit(self.src,self.out)
            args=run.call_args.args[0]
            self.assertEqual(args[:5],['/usr/bin/lp','-d',helper.QUEUE,'-n','1'])
            self.assertIn('PageSize='+helper.PROFILE,args)
            self.assertIn('DymoContinuousPaper=0',args)
            self.assertEqual(run.call_count,2)
        second=self.root/'recrop.pdf'
        helper.prepare(self.src,second,'manual',[3,4,31,70,True])
        with patch.object(helper.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'','')) as run:
            with self.assertRaisesRegex(RuntimeError,'ya fue enviada'):
                helper.submit(self.src,second)
            self.assertEqual(run.call_count,1) # queue check only, not lp
    def test_corrupt_output_refused(self):
        helper.prepare(self.src,self.out,'auto')
        with self.out.open('ab') as f: f.write(b'changed')
        with patch.object(helper.subprocess,'run') as run:
            with self.assertRaisesRegex(RuntimeError,'salida cambió'):
                helper.submit(self.src,self.out)
            run.assert_not_called()
    def test_uncertain_submission_locks(self):
        helper.prepare(self.src,self.out,'auto')
        with patch.object(helper.subprocess,'run') as run:
            run.side_effect=[subprocess.CompletedProcess([],0,'',''),subprocess.CompletedProcess([],1,'','uncertain')]
            with self.assertRaisesRegex(RuntimeError,'No confirmado'):helper.submit(self.src,self.out)
        with patch.object(helper.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'','')) as run:
            with self.assertRaisesRegex(RuntimeError,'ya fue enviada'):helper.submit(self.src,self.out)
            self.assertEqual(run.call_count,1)
if __name__=='__main__':unittest.main()
