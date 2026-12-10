"""Child-process Manim entry point with repeated PNG frames preserved."""


def install_png_repeat_fix(writer_class):
    """Expand frozen frames only for PNG output; leave video handling unchanged."""
    original = writer_class.write_frame

    def write_frame(self, pixels, *, repeat=1):
        if self.output_spec.is_image_sequence:
            for _ in range(repeat):
                original(self, pixels.copy(), repeat=1)
        else:
            original(self, pixels, repeat=repeat)

    writer_class.write_frame = write_frame


if __name__ == '__main__':
    from manim.scene.scene_file_writer import SceneFileWriter
    from manim.__main__ import main

    install_png_repeat_fix(SceneFileWriter)
    main()
