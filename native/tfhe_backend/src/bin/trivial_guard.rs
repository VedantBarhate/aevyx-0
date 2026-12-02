use std::{env, error::Error, fs::File, io::{BufReader, Read}, path::Path};
use tfhe::{safe_serialization::safe_deserialize, CompressedServerKey, FheInt32};

fn main() -> Result<(), Box<dyn Error>> {
    let mut args = env::args().skip(1);
    let mode = args.next().ok_or("missing guard mode")?;
    let path = args.next().ok_or("missing public path")?;
    if mode == "key" && args.next().is_none() {
        let mut reader = BufReader::new(File::open(path)?);
        let _: CompressedServerKey = safe_deserialize(&mut reader, 64 * 1024 * 1024)?;
        if reader.read(&mut [0])? != 0 {
            return Err("extra data after public server key".into());
        }
        return Ok(());
    }
    if mode != "inputs" {
        return Err("unknown guard mode".into());
    }
    let context: usize = args.next().ok_or("missing context")?.parse()?;
    if args.next().is_some() || !(1..=16).contains(&context) {
        return Err("invalid context".into());
    }
    for row in 0..context {
        for col in 0..8 {
            let file = File::open(Path::new(&path).join(format!("input-{row}-{col}.bin")))?;
            let mut reader = BufReader::new(file);
            let value: FheInt32 = safe_deserialize(&mut reader, 8 * 1024 * 1024)?;
            let (radix, _, _, _) = value.into_raw_parts();
            if !radix.is_trivial() || reader.read(&mut [0])? != 0 {
                return Err("only public-trivial diagnostic inputs are accepted".into());
            }
        }
    }
    Ok(())
}
